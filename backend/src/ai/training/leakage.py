"""The 3 leakage checks of a training. See docs/MODELS.md."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
import psycopg

import queries
from ai.ml_client import MlClient
from ai.prediction.horizon_chance_service import fixture_rows
from ai.training.fitting import fit, predict
from ai.training.play_classifier import CHANCE_TYPES
from ai.training.training import SplitSeasons, TrainingSpec
from config import GameDataSchema
from db import read_frame
from features.expected_rotation import ANY_POSITION, OPPONENT_SEASONS, GameBefore, Position, past_games, points_allowed
from features.player_features import (
    DecayedAverages,
    back_to_back,
    feature_row,
    read_team_mates,
    season_history,
)
from features.usual_rotation import ROSTER_TEAM_GAMES

# The most R2 of a model that learns from shuffled targets.
SHUFFLED_R2 = 0.02


@dataclass(frozen=True)
class Check:
    test: str
    passed: bool
    detail: str


def season_order(train: pd.DataFrame, final: pd.DataFrame, seasons: SplitSeasons) -> Check:
    """Every train row is from before the scored season."""
    last_train, last_final = int(train["season_start"].max()), int(final["season_start"].max())
    return Check(
        "Season order",
        last_train < seasons.validation_season and last_final < seasons.test_season,
        f"Train rows end in {last_train} for the validation season {seasons.validation_season}, "
        f"and in {last_final} for the test season {seasons.test_season}.",
    )


def shuffled_target(
    ml: MlClient,
    spec: TrainingSpec,
    features: list[str],
    train: pd.DataFrame,
    validation: pd.DataFrame,
    random: np.random.Generator,
) -> list[Check]:
    """A model that learns from shuffled answers must predict nothing. Return 1 check for each target."""
    shuffled = train.copy()
    shuffled[spec.targets] = train[spec.targets].to_numpy()[random.permutation(len(train))]
    model = fit(ml, spec.algorithm, features, spec.targets, shuffled)
    actual = validation[spec.targets].to_numpy()
    errors = ((actual - predict(ml, model, validation)) ** 2).sum(axis=0)
    spread = ((actual - actual.mean(axis=0)) ** 2).sum(axis=0)
    checks = []
    for error, total in zip(errors, spread, strict=True):
        r2 = float(1 - error / total) if total else 0.0
        checks.append(Check("Shuffled target", r2 <= SHUFFLED_R2, f"R2 {r2:.4f}, at most {SHUFFLED_R2}."))
    return checks


def earlier_games(
    conn: psycopg.Connection,
    spec: TrainingSpec,
    features: list[str],
    day_rows: pd.DataFrame,
    schema: GameDataSchema,
    weights: dict[str, float],
    positions: dict[str, Position],
) -> Check:
    """The features of 1 day, built again from the games before the day, equal the stored ones (day_rows).

    The rows are built with the functions that build the rows of the app.
    """
    day = day_rows["game_date"].iloc[0]
    season = int(day_rows["season_start"].iloc[0])
    if spec.data == "game_features":
        rebuilt = _game_day(conn, day_rows["game_id"].tolist(), season, day, schema, weights)
    else:
        rebuilt = _player_day(conn, day_rows, season, day, schema, positions)
    different = ~np.isclose(
        rebuilt[features].to_numpy(float), day_rows[features].to_numpy(float), atol=1e-9, equal_nan=True
    )
    columns = [feature for feature, changed in zip(features, different.any(axis=0), strict=True) if changed]
    detail = f"{day.date()}: {len(day_rows)} rows, {int(different.sum())} values differ."
    return Check("Earlier games only", not columns, f"{detail} {', '.join(columns)}".strip())


def _game_day(
    conn: psycopg.Connection,
    game_ids: Sequence[str],
    season: int,
    day: pd.Timestamp,
    schema: GameDataSchema,
    weights: dict[str, float],
) -> pd.DataFrame:
    fixtures = read_frame(conn, queries.GAMES_OF_DAY, (season, day), schema.games)
    return fixture_rows(conn, fixtures, season, schema, weights).loc[list(game_ids)]


def _player_day(
    conn: psycopg.Connection,
    day_rows: pd.DataFrame,
    season: int,
    day: pd.Timestamp,
    schema: GameDataSchema,
    positions: dict[str, Position],
) -> pd.DataFrame:
    """Build the player rows of 1 day as the app does: from the games before the day and the injury reports of the day."""
    dtypes = {**schema.player_games, "game_date": "datetime64[ns]", "season_start": "int64"}
    team_ids = day_rows["team_id"].unique().tolist()
    listed = read_frame(conn, queries.SEASON_PLAYERS_OF_TEAMS, (season, day, team_ids), dtypes)
    player_ids = sorted({*day_rows["player_id"], *listed["player_id"]})
    games = read_frame(conn, queries.PLAYERS_EARLIER_GAMES, (player_ids, day), dtypes)
    played = dict(iter(games[games["minutes"] > 0].groupby("player_id")))
    averages = {player_id: DecayedAverages.of_games(earlier, schema) for player_id, earlier in played.items()}
    of_day = read_frame(conn, queries.GAMES_OF_DAY, (season, day), schema.games)
    sides = {row["game_id"]: (row["home_team_id"], row["away_team_id"]) for row in of_day.to_dict("records")}
    allowed = points_allowed(read_frame(conn, queries.GAMES_BEFORE_DAY, (season - OPPONENT_SEASONS, day), schema.games))
    before = {}
    for game_id, team_id in day_rows[["game_id", "team_id"]].drop_duplicates().to_numpy().tolist():
        days = read_frame(
            conn,
            queries.TEAM_RECENT_DAYS,
            (team_id, team_id, season, day, ROSTER_TEAM_GAMES),
            {"game_date": dtypes["game_date"]},
        )
        injuries = read_frame(conn, queries.GAME_TEAM_INJURIES, (game_id, team_id), schema.injury_reports)
        statuses = dict(zip(injuries["person_id"], injuries["status"], strict=True))
        listed_chances = read_frame(conn, queries.GAME_TEAM_CHANCES, (game_id, team_id), CHANCE_TYPES)
        chances = dict(zip(listed_chances["player_id"], listed_chances["chance"], strict=True))
        team_days = days["game_date"].tolist()
        home_id, away_id = sides[game_id]
        before[(game_id, team_id)] = GameBefore(
            day,
            team_id,
            int(team_id == home_id),
            read_team_mates(
                played, averages, team_id, team_days, statuses, schema, chances=chances, positions=positions
            ),
            back_to_back(team_days, day),
            allowed.factor(away_id if team_id == home_id else home_id, season),
        )
    rows = []
    for row in day_rows.to_dict("records"):
        player_id = row["player_id"]
        rows.append(
            feature_row(
                player_id,
                positions.get(player_id, ANY_POSITION),
                season_history(played[player_id], season, schema),
                past_games(played[player_id]),
                averages[player_id],
                before[(row["game_id"], row["team_id"])],
                schema,
            )
        )
    return pd.DataFrame(rows)
