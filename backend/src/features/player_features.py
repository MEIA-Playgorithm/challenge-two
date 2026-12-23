"""Build the features of each player in each game from his games on earlier days. The targets are his statistics."""

from collections import defaultdict, deque

import numpy as np
import pandas as pd

from config import GameDataSchema

PLAYER_KEYS = ["game_id", "player_id", "team_id", "game_date", "season_start"]
PLAYER_KEY_DTYPES = {
    "game_id": "str",
    "player_id": "str",
    "team_id": "str",
    "game_date": "datetime64[ns]",
    "season_start": "int64",
}
PLAYER_INTEGER_COLUMNS = ["home", "history_count", "rest_days"]


def player_feature_dtypes(schema: GameDataSchema) -> dict[str, str]:
    """Return the dtype of each column of the player feature table."""
    return {
        **PLAYER_KEY_DTYPES,
        **{
            column: "int64" if column in PLAYER_INTEGER_COLUMNS else "float64"
            for column in schema.player_feature_columns
        },
        **dict.fromkeys(schema.player_targets, "float64"),
    }


def player_feature_row(history: deque, day: pd.Timestamp, home: int, schema: GameDataSchema) -> dict:
    """Return the model columns of a player before a game, from his earlier games of the season.

    The history holds a (date, statistics) pair for each game, oldest first. It holds at most the largest window.
    """
    row = {
        "home": home,
        "history_count": len(history),
        "rest_days": min((day - history[-1][0]).days, 30),
    }
    values = np.array([stats for _, stats in history], dtype=float)
    for index, stat in enumerate(schema.player_history):
        for window in schema.player_windows:
            row[f"{stat}_last{window}"] = float(np.nanmean(values[-window:, index]))
    return row


def season_history(games: pd.DataFrame, season_start: int, schema: GameDataSchema) -> deque:
    """Return the history of player_feature_row from the played games of a player before the game, oldest first."""
    season = games[games["season_start"] == season_start].tail(max(schema.player_windows))
    return deque(zip(season["game_date"], season[schema.player_history].to_numpy().tolist(), strict=True))


def build_player_features(player_games: pd.DataFrame, games: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return one row for each game that a player played. A result only counts for games on later days."""
    data = player_games.merge(
        games[["game_id", "game_date", "season_start", "home_team_id"]],
        on="game_id",
        validate="many_to_one",
    )
    data = data[data["minutes"] > 0]
    targets = schema.player_targets
    histories = defaultdict(lambda: deque(maxlen=max(schema.player_windows)))
    rows = []
    for day, daily in data.sort_values(["game_date", "game_id", "player_id"]).groupby("game_date", sort=True):
        players = daily.to_dict("records")
        for player in players:
            history = histories[(player["player_id"], player["season_start"])]
            if len(history) < schema.player_min_games or any(pd.isna(player[target]) for target in targets):
                continue
            row = {
                "game_id": player["game_id"],
                "player_id": player["player_id"],
                "team_id": player["team_id"],
                "game_date": day,
                "season_start": player["season_start"],
                **player_feature_row(history, day, int(player["team_id"] == player["home_team_id"]), schema),
            }
            row.update({target: float(player[target]) for target in targets})
            rows.append(row)
        # A result of this day cannot change the features of another game on this day.
        for player in players:
            histories[(player["player_id"], player["season_start"])].append(
                (day, [player[stat] for stat in schema.player_history]),
            )
    columns = PLAYER_KEYS + schema.player_feature_columns + targets
    return pd.DataFrame(rows, columns=columns).astype(player_feature_dtypes(schema))
