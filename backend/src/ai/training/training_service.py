from dataclasses import asdict

import numpy as np
import pandas as pd
from psycopg import sql

from ai.ml_client import MlClient
from ai.training.classification import train_classifiers
from ai.training.evidence import SEED, build_evidence
from ai.training.fitting import fit, predict
from ai.training.leakage import earlier_games
from ai.training.lineups import starter_rows, train_lineups
from ai.training.model_repository import ModelRepository
from ai.training.play_classifier import PLAY_CANDIDATES, play_rule_metrics, read_play_rows, rotation_rows
from ai.training.player_comparison import train_players
from ai.training.player_roles import SEASON_TOTALS, train_roles
from ai.training.scores import score
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec
from config import GameDataSchema, table_columns
from db import connect, read_frame
from errors import InvalidDataError, ModelNotFoundError
from features.availability_features import AVAILABILITY_FEATURES
from features.expected_rotation import Position, position_shares
from features.player_features import player_feature_dtypes
from preparation.raw_data_service import RawDataService
from settings import DatabaseSettings


class TrainingService:
    """Train a model of the config file with the ML service, score it and save it as a new version with its evidence."""

    def __init__(
        self,
        ml_client: MlClient,
        model_repository: ModelRepository,
        specs: list[TrainingSpec],
        schema: GameDataSchema,
        seasons: SplitSeasons,
        database: DatabaseSettings,
        weights: dict[str, float],
        raw_data_service: RawDataService,
    ) -> None:
        self._ml = ml_client
        self._models = model_repository
        self._specs = {spec.name: spec for spec in specs}
        self._schema = schema
        self._seasons = seasons
        self._database = database
        self._weights = weights
        self._raw_data = raw_data_service

    def train(self, name: str) -> ModelVersion:
        if name not in self._specs:
            raise ModelNotFoundError(name)
        spec = self._specs[name]
        if spec.algorithm == "lineup_comparison":
            with connect(self._database) as conn:
                games = read_frame(
                    conn,
                    "SELECT * FROM games WHERE season_start BETWEEN %s AND %s ORDER BY game_date, game_id",
                    (spec.first_season, self._seasons.test_season),
                    self._schema.games,
                )
                players = read_frame(
                    conn,
                    "SELECT p.* FROM player_games p JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s",
                    (spec.first_season, self._seasons.test_season),
                    self._schema.player_games,
                )
            accepted, rejected = starter_rows(games, players)
            return train_lineups(self._ml, self._models, accepted, rejected, self._seasons)
        if spec.algorithm == "k_means":
            with connect(self._database) as conn:
                totals = read_frame(
                    conn,
                    SEASON_TOTALS,
                    (spec.first_season, self._seasons.test_season),
                    {**self._schema.player_games, "season_start": "int64"},
                )
            return train_roles(self._ml, self._models, spec, totals, self._seasons)
        if spec.algorithm == "play_classifier":
            with connect(self._database) as conn:
                played = read_play_rows(conn, (spec.first_season, self._seasons.test_season))
            players = rotation_rows(played)
            names = spec.features or AVAILABILITY_FEATURES
            return train_classifiers(
                self._ml, self._models, spec, names, players, self._seasons, play_rule_metrics, PLAY_CANDIDATES
            )
        features = spec.features or table_columns(spec.data, self._schema)
        rows = self._read_rows(spec, features)

        if spec.algorithm == "win_classifier":
            return train_classifiers(self._ml, self._models, spec, features, rows, self._seasons)

        if spec.algorithm == "player_comparison":
            return train_players(self._ml, self._models, spec, features, rows, self._seasons)

        season = rows["season_start"]
        train = rows[season < self._seasons.validation_season]
        validation = rows[season == self._seasons.validation_season]
        test = rows[season == self._seasons.test_season]
        if train.empty or validation.empty or test.empty:
            raise InvalidDataError(f"{spec.data} has no train, validation or test rows for {name}")
        final = pd.concat([train, validation])

        # The model of the train rows is scored on the validation season.
        trial_model = fit(self._ml, spec.algorithm, features, spec.targets, train)
        validation_actual = validation[spec.targets].to_numpy()
        validation_predicted = predict(self._ml, trial_model, validation)
        residual_std = (validation_actual - validation_predicted).std(axis=0, ddof=1)

        # The saved model also learns from the validation season, and is scored on the test season.
        final_model = fit(self._ml, spec.algorithm, features, spec.targets, final)
        test_predicted = predict(self._ml, final_model, test)

        # The evidence. The leakage check of 1 day uses a random day of the test season.
        day = np.random.default_rng(SEED).choice(test["game_date"].unique())
        with connect(self._database) as conn:
            check = earlier_games(
                conn, spec, features, test[test["game_date"] == day], self._schema, self._weights, self._positions(spec)
            )
        evidence = build_evidence(self._ml, spec, features, rows, self._seasons, trial_model, final_model, check)

        return self._models.save(
            ModelVersion(
                name=name,
                data=spec.data,
                algorithm=spec.algorithm,
                features=features,
                targets=spec.targets,
                first_season=spec.first_season,
                validation_season=self._seasons.validation_season,
                test_season=self._seasons.test_season,
                rows={"train": len(train), "validation": len(validation), "final": len(final), "test": len(test)},
                validation=score(spec.targets, validation_actual, validation_predicted),
                test=score(spec.targets, test[spec.targets].to_numpy(), test_predicted),
                residual_std=dict(zip(spec.targets, residual_std.tolist(), strict=True)),
                model=final_model,
                evidence=[asdict(entry) for entry in evidence],
            )
        )

    def _positions(self, spec: TrainingSpec) -> dict[str, Position]:
        """Return the position of each player, which only the player rows need."""
        return position_shares(self._raw_data.frame("players")) if spec.data == "player_features" else {}

    def _read_rows(self, spec: TrainingSpec, features: list[str]) -> pd.DataFrame:
        """Read the feature table from first_season to the season after the test season, without the rows that miss a target.

        The rows hold the features, the targets, the baseline columns and the keys of the game.
        """
        dtypes = self._schema.features if spec.data == "game_features" else player_feature_dtypes(self._schema)
        baseline_columns = [rule["column"] for rule in spec.baselines.values()]
        columns = [*features, *baseline_columns, *(column for group in spec.ablation.values() for column in group)]
        unknown = sorted(set(columns) - set(table_columns(spec.data, self._schema)))
        if unknown:
            raise InvalidDataError(f"{spec.data} has no model columns {unknown}")
        keys = ["season_start", "game_date", "game_id"]
        if spec.data == "player_features":
            keys += ["player_id", "team_id"]
        selected = list(dict.fromkeys([*keys, *features, *baseline_columns, *spec.targets]))
        query = sql.SQL("SELECT {} FROM {} WHERE season_start BETWEEN %s AND %s ORDER BY game_date, game_id").format(
            sql.SQL(", ").join(sql.Identifier(column) for column in selected), sql.Identifier(spec.data)
        )
        with connect(self._database) as conn:
            rows = read_frame(conn, query, (spec.first_season, self._seasons.test_season + 1), dtypes)
        return rows.dropna(subset=spec.targets)
