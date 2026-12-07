"""Build the features that tell if a listed player plays a game, from his listed games on earlier days.

The target played is 1 when the player has more than 0 minutes.
"""

from collections import Counter, defaultdict, deque

import numpy as np
import pandas as pd

AVAILABILITY_KEYS = ["game_id", "player_id", "team_id", "game_date", "season_start"]
# Note: "minutes_last10" is the mean minutes over the last 10 games the player PLAYED (not the last 10 listed games).
AVAILABILITY_FEATURE_COLUMNS = [
    "played_share_last5",
    "played_share_last10",
    "played_previous",
    "missed_streak",
    "days_since_last_played",
    "minutes_last10",
    "season_listed_games",
    "team_back_to_back",
    "home",
]
AVAILABILITY_TARGET = "played"
AVAILABILITY_DTYPES = {
    "game_id": "str",
    "player_id": "str",
    "team_id": "str",
    "game_date": "datetime64[ns]",
    "season_start": "int64",
    "played_share_last5": "float64",
    "played_share_last10": "float64",
    "played_previous": "float64",
    "missed_streak": "int64",
    "days_since_last_played": "float64",
    "minutes_last10": "float64",
    "season_listed_games": "int64",
    "team_back_to_back": "int64",
    "home": "int64",
    "played": "int64",
}
SHORT_WINDOW = 5
LONG_WINDOW = 10
MAX_DAYS_SINCE_PLAYED = 60


class PlayerAvailabilityHistory:
    """The listed games of one player, in the order they happened. A listed game is a game with a row for the player."""

    def __init__(self) -> None:
        self.listed: deque[int] = deque(maxlen=LONG_WINDOW)
        self.minutes: deque[float] = deque(maxlen=LONG_WINDOW)
        self.last_played: pd.Timestamp | None = None
        self.missed_streak = 0
        self.season_games: Counter[int] = Counter()

    def add(self, day: pd.Timestamp, season: int, minutes: float, *, played: bool) -> None:
        self.listed.append(int(played))
        self.season_games[season] += 1
        if played:
            self.minutes.append(minutes)
            self.last_played = day
            self.missed_streak = 0
        else:
            self.missed_streak += 1


def availability_feature_row(
    history: PlayerAvailabilityHistory,
    day: pd.Timestamp,
    season: int,
    team_back_to_back: int,
    home: int,
) -> dict:
    """Return the model columns of a listed player before a game, from his listed games on earlier days."""
    recent = list(history.listed)
    days = min((day - history.last_played).days, MAX_DAYS_SINCE_PLAYED) if history.last_played is not None else np.nan
    return {
        "played_share_last5": float(np.mean(recent[-SHORT_WINDOW:])) if recent else np.nan,
        "played_share_last10": float(np.mean(recent)) if recent else np.nan,
        "played_previous": float(recent[-1]) if recent else np.nan,
        "missed_streak": history.missed_streak,
        "days_since_last_played": days,
        "minutes_last10": float(np.mean(history.minutes)) if history.minutes else np.nan,
        "season_listed_games": history.season_games[season],
        "team_back_to_back": team_back_to_back,
        "home": home,
    }


def team_game_days(games: pd.DataFrame) -> set[tuple[str, pd.Timestamp]]:
    """Return a (team id, day) pair for each game of each team."""
    days = set(zip(games["home_team_id"], games["game_date"], strict=True))
    return days | set(zip(games["away_team_id"], games["game_date"], strict=True))


def played_the_day_before(team_days: set[tuple[str, pd.Timestamp]], team_id: str, day: pd.Timestamp) -> int:
    """Return 1 when the team has a game on the day before."""
    return int((team_id, day - pd.Timedelta(days=1)) in team_days)


def build_availability_features(player_games: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Return one row for each listed player in each game. A result only counts for games on later days."""
    data = player_games.merge(
        games[["game_id", "game_date", "season_start", "home_team_id"]],
        on="game_id",
        validate="many_to_one",
    )
    team_days = team_game_days(games)
    histories = defaultdict(PlayerAvailabilityHistory)
    rows = []
    for _, daily in data.sort_values(["game_date", "game_id", "player_id"]).groupby("game_date", sort=True):
        day = daily["game_date"].iloc[0]
        players = daily.to_dict("records")
        for player in players:
            played = player["minutes"] > 0
            row = {key: player[key] for key in AVAILABILITY_KEYS if key != "game_date"}
            row["game_date"] = day
            back_to_back = played_the_day_before(team_days, player["team_id"], day)
            row.update(
                availability_feature_row(
                    histories[player["player_id"]],
                    day,
                    int(player["season_start"]),
                    back_to_back,
                    int(player["team_id"] == player["home_team_id"]),
                ),
            )
            row[AVAILABILITY_TARGET] = int(played)
            rows.append(row)
        # A result of this day cannot change the features of another game on this day.
        for player in players:
            histories[player["player_id"]].add(
                day,
                int(player["season_start"]),
                player["minutes"],
                played=player["minutes"] > 0,
            )
    columns = AVAILABILITY_KEYS + AVAILABILITY_FEATURE_COLUMNS + [AVAILABILITY_TARGET]
    return pd.DataFrame(rows, columns=columns).astype(AVAILABILITY_DTYPES)
