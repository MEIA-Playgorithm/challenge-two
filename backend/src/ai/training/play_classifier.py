"""Learn how likely a listed player is to play, from what is known the day before. See docs/AVAILABILITY.md.

The model player_availability compares the candidates and keeps the evidence. The preparation fits the chosen method once
for each season, only on the seasons before it, and stores the chances. So the game result model learns from chances
that are as uncertain as the ones of the app.
"""

import numpy as np
import pandas as pd
import psycopg

from ai.ml_client import MlClient
from ai.training.classification import metrics
from config import GameDataSchema
from db import read_frame
from features.availability_features import AVAILABILITY_FEATURES, STATUSES, availability_rows

# The candidate with the lowest log loss on the 4 seasons before the test season.
PLAY_ALGORITHM = "gradient_boosting"
PLAY_PARAMETERS = {"l2_regularization": 1.0}
# The model learns from the rotation players and is scored on them: they decide the plan.
ROTATION_MINUTES = 12
# With fewer earlier rows, a season has no chances and the app follows the injury report.
MIN_ROWS = 1000
CHANCE_TYPES = {
    "game_id": "str",
    "game_date": "datetime64[ns]",
    "team_id": "str",
    "player_id": "str",
    "chance": "float64",
}


def rotation_rows(rows: pd.DataFrame) -> pd.DataFrame:
    return rows[rows["recent_minutes"] >= ROTATION_MINUTES]


def read_play_rows(conn: psycopg.Connection, schema: GameDataSchema, seasons: tuple[int, int]) -> pd.DataFrame:
    """Return the rows of every listed player of these seasons. The season before them gives the last games of July."""
    first, last = seasons
    span = (first - 1, last)
    games = read_frame(conn, "SELECT * FROM games WHERE season_start BETWEEN %s AND %s", span, schema.games)
    of_games = "SELECT t.* FROM {} t JOIN games g USING (game_id) WHERE g.season_start BETWEEN %s AND %s"
    player_games = read_frame(conn, of_games.format("player_games"), span, schema.player_games)
    reports = read_frame(conn, of_games.format("injury_reports"), span, schema.injury_reports)
    rows = availability_rows(games, player_games, reports)
    return rows[rows["season_start"] >= first].reset_index(drop=True)


def fit_play_model(ml: MlClient, rows: pd.DataFrame) -> dict:
    """Fit the model on the rotation players of these rows."""
    train = rotation_rows(rows)
    return ml.train(
        PLAY_ALGORITHM,
        AVAILABILITY_FEATURES,
        ["played"],
        train[AVAILABILITY_FEATURES].to_numpy().tolist(),
        train[["played"]].to_numpy().tolist(),
        parameters=PLAY_PARAMETERS,
        task="classification",
    )


def season_chances(ml: MlClient, rows: pd.DataFrame) -> pd.DataFrame:
    """Return the chance to play of each row, from a model that saw only the seasons before it: the table play_chances."""
    parts = []
    for season, of_season in rows.groupby("season_start"):
        earlier = rotation_rows(rows[rows["season_start"] < season])
        if len(earlier) < MIN_ROWS:
            continue
        model = fit_play_model(ml, earlier)
        predicted = ml.predict(model, of_season[AVAILABILITY_FEATURES].to_numpy().tolist())
        parts.append(of_season.assign(chance=[values[0] for values in predicted])[list(CHANCE_TYPES)])
    return (
        pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=list(CHANCE_TYPES)).astype(CHANCE_TYPES)
    )


def play_rule_metrics(scored: pd.DataFrame, history: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Score 2 simple rules: the share of the players who play, and the same share for each status and missed games.

    The second rule is a table: for a player with this status who missed 0, 1, 2 or more games, how often did he play?
    """

    def group(rows: pd.DataFrame) -> pd.Series:
        status = sum((rows[f"status_{name.lower()}"] * (place + 1) for place, name in enumerate(STATUSES)), 0)
        return status * 10 + rows["missed_games"].clip(upper=2)

    mean = history["played"].mean()
    table = history.groupby(group(history))["played"].mean()
    actual = scored["played"].to_numpy()
    return {
        "played_share": metrics(actual, np.full(len(scored), mean)),
        "status_table": metrics(actual, group(scored).map(table).fillna(mean).to_numpy()),
    }
