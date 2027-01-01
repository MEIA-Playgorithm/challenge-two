"""Score the expected wins of all the teams of a season, from 3 replay dates."""

import numpy as np
import pandas as pd
import psycopg
from psycopg import sql

import queries
from ai.evaluation.season_spread import TeamOutlook
from ai.ml_client import MlClient
from ai.prediction.horizon_chance_service import fixture_rows
from ai.training.fitting import fit, predict
from ai.training.training import TrainingSpec
from config import GameDataSchema
from db import read_frame

# The replay dates: the day when the league has played this share of its games (about 0, 30 and 55 for each team).
SEASON_SHARES = (0.0, 30 / 82, 55 / 82)

TRAINING_ROWS = """
    SELECT {} FROM game_features
    WHERE season_start BETWEEN %s AND %s
    ORDER BY game_date, game_id
"""


def season_model(
    conn: psycopg.Connection, ml: MlClient, spec: TrainingSpec, features: list[str], schema: GameDataSchema, season: int
) -> tuple[dict, float]:
    """Return the game result model of a season and the spread of its margin errors, from earlier seasons only.

    The spread comes from the season before, with a model that did not see it, as in the training of the app.
    """
    columns = ["season_start", *features, *spec.targets]
    query = sql.SQL(TRAINING_ROWS).format(sql.SQL(", ").join(sql.Identifier(column) for column in columns))
    rows = read_frame(conn, query, (spec.first_season, season - 1), schema.features).dropna(subset=spec.targets)
    earlier = rows[rows["season_start"] < season - 1]
    last = rows[rows["season_start"] == season - 1]
    trial = fit(ml, spec.algorithm, features, spec.targets, earlier)
    errors = last[spec.targets].to_numpy() - predict(ml, trial, last)
    return fit(ml, spec.algorithm, features, spec.targets, rows), float(errors.std(ddof=1))


def team_outlooks(
    conn: psycopg.Connection,
    ml: MlClient,
    model: dict,
    schema: GameDataSchema,
    weights: dict[str, float],
    season: int,
    share: float,
) -> list[TeamOutlook]:
    """Return the outlook of each team on the replay date, from what is known before that day."""
    games = read_frame(conn, queries.SEASON_GAMES, (season,), schema.games)
    first_day = games["game_date"].iloc[int(share * len(games))]
    left = games[games["game_date"] >= first_day]
    features = fixture_rows(conn, left, season, schema, weights).loc[left["game_id"]]
    left = left.assign(margin=predict(ml, model, features)[:, 0], home_won=left["home_score"] > left["away_score"])
    home = left[["home_team_id", "margin", "home_won"]].set_axis(["team", "margin", "won"], axis=1)
    away = pd.DataFrame({"team": left["away_team_id"], "margin": -left["margin"], "won": ~left["home_won"]})
    return [
        TeamOutlook(rows["margin"].tolist(), int(np.sum(rows["won"])))
        for _, rows in pd.concat([home, away]).groupby("team")
    ]
