"""How often the real result of a player is inside his 80% range."""

import numpy as np
import psycopg
from psycopg import sql

from ai.evaluation.evaluation import RangeCoverage
from ai.ml_client import MlClient
from ai.prediction.production import player_range
from ai.training.fitting import predict
from ai.training.training import ModelVersion
from config import GameDataSchema
from db import read_frame
from features.player_features import player_feature_dtypes


def range_coverage(
    conn: psycopg.Connection, ml: MlClient, model: ModelVersion, schema: GameDataSchema, season: int
) -> list[RangeCoverage]:
    """Return the coverage of each target of the player model over the players who played in a season."""
    columns = list(dict.fromkeys([*model.features, *model.targets]))
    query = sql.SQL("SELECT {} FROM player_features WHERE season_start = %s").format(
        sql.SQL(", ").join(sql.Identifier(column) for column in columns)
    )
    rows = read_frame(conn, query, (season,), player_feature_dtypes(schema)).dropna(subset=model.targets)
    if rows.empty:
        return []
    # The app shows no prediction below 0.
    predicted = np.maximum(predict(ml, model.model, rows), 0.0)
    answer = []
    for index, target in enumerate(model.targets):
        limits = [player_range(model, target, value) for value in predicted[:, index]]
        inside = [limit.low <= real <= limit.high for limit, real in zip(limits, rows[target], strict=True)]
        answer.append(RangeCoverage(season, target, len(rows), float(np.mean(inside))))
    return answer
