import numpy as np
import pandas as pd
from psycopg import sql

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.scores import score
from ai.training.training import ModelVersion, SplitSeasons, TrainingSpec
from config import GameDataSchema, table_columns
from db import connect, read_frame
from errors import InvalidDataError, ModelNotFoundError
from features.player_features import player_feature_dtypes
from settings import DatabaseSettings


class TrainingService:
    """Train a model of the config file with the ML service, score it and save it as a new version."""

    def __init__(
        self,
        ml_client: MlClient,
        model_repository: ModelRepository,
        specs: list[TrainingSpec],
        schema: GameDataSchema,
        seasons: SplitSeasons,
        database: DatabaseSettings,
    ) -> None:
        self._ml = ml_client
        self._models = model_repository
        self._specs = {spec.name: spec for spec in specs}
        self._schema = schema
        self._seasons = seasons
        self._database = database

    def train(self, name: str) -> ModelVersion:
        if name not in self._specs:
            raise ModelNotFoundError(name)
        spec = self._specs[name]
        features = spec.features or table_columns(spec.data, self._schema)
        rows = self._read_rows(spec, features)

        season = rows["season_start"]
        train = rows[season < self._seasons.validation_season]
        validation = rows[season == self._seasons.validation_season]
        test = rows[season == self._seasons.test_season]
        if train.empty or validation.empty or test.empty:
            raise InvalidDataError(f"{spec.data} has no train, validation or test rows for {name}")
        final = pd.concat([train, validation])

        # The model of the train rows is scored on the validation season.
        trial_model = self._fit(spec, features, train)
        validation_actual = validation[spec.targets].to_numpy()
        validation_predicted = np.array(self._ml.predict(trial_model, validation[features].to_numpy().tolist()))
        residual_std = (validation_actual - validation_predicted).std(axis=0, ddof=1)

        # The saved model also learns from the validation season, and is scored on the test season.
        final_model = self._fit(spec, features, final)
        test_predicted = np.array(self._ml.predict(final_model, test[features].to_numpy().tolist()))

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
            )
        )

    def _read_rows(self, spec: TrainingSpec, features: list[str]) -> pd.DataFrame:
        """Read the feature table from first_season to the test season, without the rows that miss a target."""
        dtypes = self._schema.features if spec.data == "game_features" else player_feature_dtypes(self._schema)
        unknown = [feature for feature in features if feature not in table_columns(spec.data, self._schema)]
        if unknown:
            raise InvalidDataError(f"{spec.data} has no model columns {unknown}")
        columns = ["season_start", *features, *spec.targets]
        query = sql.SQL("SELECT {} FROM {} WHERE season_start BETWEEN %s AND %s ORDER BY game_date, game_id").format(
            sql.SQL(", ").join(sql.Identifier(column) for column in columns), sql.Identifier(spec.data)
        )
        with connect(self._database) as conn:
            rows = read_frame(conn, query, (spec.first_season, self._seasons.test_season), dtypes)
        return rows.dropna(subset=spec.targets)

    def _fit(self, spec: TrainingSpec, features: list[str], rows: pd.DataFrame) -> dict:
        return self._ml.train(
            spec.algorithm,
            features,
            spec.targets,
            rows[features].to_numpy().tolist(),
            rows[spec.targets].to_numpy().tolist(),
        )
