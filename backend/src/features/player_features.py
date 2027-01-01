"""Build the features of each player in each game from his games on earlier days. The targets are his statistics."""

from collections import defaultdict, deque
from collections.abc import Collection

import numpy as np
import pandas as pd

from config import GameDataSchema
from features.expected_rotation import (
    ANY_POSITION,
    LAST_GAMES,
    GameBefore,
    PastGame,
    PlayerForm,
    PointsAllowed,
    Position,
    TeamMate,
    past_game,
    past_games,
    rotation_inputs,
    start_share,
)
from features.usual_rotation import ROSTER_TEAM_GAMES, TEAM_MINUTES

PLAYER_KEYS = ["game_id", "player_id", "team_id", "game_date", "season_start"]
PLAYER_KEY_DTYPES = {
    "game_id": "str",
    "player_id": "str",
    "team_id": "str",
    "game_date": "datetime64[ns]",
    "season_start": "int64",
}
PLAYER_INTEGER_COLUMNS = ["home", "history_count", "rest_days"]
# The least usual minutes that a team counts with. It keeps minutes_scale at 2 or less when few players are known.
LEAST_TEAM_MINUTES = 120


class DecayedAverages:
    """The decayed averages of the earlier games of 1 player: 1 row for each decay, 1 column for each decayed stat.

    A game loses half of its weight after each number of games in schema.player_decays. add and of_games give the same
    numbers: the first one is for a table of many games, the second one for 1 player before 1 game.
    """

    def __init__(self, schema: GameDataSchema) -> None:
        self._keep = 0.5 ** (1 / np.array(schema.player_decays, dtype=float))[:, None]
        shape = (len(schema.player_decays), len(schema.player_decayed))
        self._sums = np.zeros(shape)
        self._weights = np.zeros(shape)

    def add(self, stats: list[float]) -> None:
        """Count 1 more game. A missing stat counts for nothing."""
        values = np.array(stats, dtype=float)
        known = ~np.isnan(values)
        self._sums = self._sums * self._keep + np.where(known, values, 0.0)
        self._weights = self._weights * self._keep + known

    def values(self) -> np.ndarray:
        return np.divide(self._sums, self._weights, out=np.full_like(self._sums, np.nan), where=self._weights > 0)

    @staticmethod
    def of_games(games: pd.DataFrame, schema: GameDataSchema) -> np.ndarray:
        """Return the averages from the played games of a player, oldest first."""
        stats = games[schema.player_decayed].to_numpy(dtype=float)
        ages = np.arange(len(stats) - 1, -1, -1)
        weights = 0.5 ** (ages / np.array(schema.player_decays, dtype=float)[:, None])
        known = ~np.isnan(stats)
        totals = weights @ known
        return np.divide(
            weights @ np.where(known, stats, 0.0), totals, out=np.full_like(totals, np.nan), where=totals > 0
        )


def usual_stat(averages: np.ndarray, stat: str, schema: GameDataSchema) -> float:
    """Return a usual statistic of a player from his decayed averages."""
    return float(averages[schema.player_decays.index(schema.player_level_decay), schema.player_decayed.index(stat)])


def usual_minutes(averages: np.ndarray, schema: GameDataSchema) -> float:
    return usual_stat(averages, "minutes", schema)


def player_form(averages: np.ndarray, schema: GameDataSchema) -> PlayerForm:
    """Return the usual minutes, and the shots and the points for each minute over the longest decay."""
    long = dict(zip(schema.player_decayed, averages[int(np.argmax(schema.player_decays))].tolist(), strict=True))
    minutes = max(1.0, long["minutes"])
    return PlayerForm(
        usual_minutes(averages, schema), long["field_goals_attempted"] / minutes, long["points"] / minutes
    )


def minutes_scale(player_id: str, own_minutes: float, team_mates: Collection[TeamMate]) -> float:
    """Return 240 divided by the usual minutes of the player and of the team mates who can play tonight.

    It is above 1 when players are missing, so the others share more minutes, and below 1 when players return.
    """
    others = sum(mate.usual_minutes for mate in team_mates if mate.player_id != player_id and mate.can_play())
    return TEAM_MINUTES / max(own_minutes + others, LEAST_TEAM_MINUTES)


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


def player_feature_row(
    history: deque,
    day: pd.Timestamp,
    home: int,
    schema: GameDataSchema,
    averages: np.ndarray,
    scale: float,
) -> dict:
    """Return the model columns of a player before a game, from his earlier games.

    The history holds a (date, statistics) pair for each game of the season, oldest first. It holds at most the largest
    window. averages comes from DecayedAverages and scale from minutes_scale.
    """
    row = {
        "home": home,
        "history_count": len(history),
        "rest_days": min((day - history[-1][0]).days, 30),
    }
    values = np.array([stats for _, stats in history], dtype=float)
    for window in schema.player_windows:
        means = np.nanmean(values[-window:], axis=0).tolist()
        row.update({f"{stat}_last{window}": mean for stat, mean in zip(schema.player_history, means, strict=True)})
    for column, stat in enumerate(schema.player_decayed):
        for index, games in enumerate(schema.player_decays):
            row[f"{stat}_decay{games}"] = float(averages[index, column])
    row["last_minutes"] = float(values[-1, schema.player_history.index("minutes")])
    row["minutes_scale"] = scale
    for stat in schema.player_decayed:
        row[f"{stat}_scaled"] = row[f"{stat}_decay{schema.player_level_decay}"] * scale
    return row


def feature_row(
    player_id: str,
    position: Position,
    history: deque,
    last_games: Collection[PastGame],
    averages: np.ndarray,
    game: GameBefore,
    schema: GameDataSchema,
) -> dict:
    """Return every model column of a player before a game. The table, the app and the leakage check all use it."""
    scale = minutes_scale(player_id, usual_minutes(averages, schema), game.team_mates)
    return {
        **player_feature_row(history, game.day, game.home, schema, averages, scale),
        **rotation_inputs(player_id, position, list(last_games), player_form(averages, schema), game),
    }


def season_history(games: pd.DataFrame, season_start: int, schema: GameDataSchema) -> deque:
    """Return the history of player_feature_row from the played games of a player before the game, oldest first."""
    season = games[games["season_start"] == season_start].tail(max(schema.player_windows))
    return deque(zip(season["game_date"], season[schema.player_history].to_numpy().tolist(), strict=True))


def read_team_mates(
    played: dict[str, pd.DataFrame],
    averages: dict[str, np.ndarray],
    team_id: str,
    team_days: list[pd.Timestamp],
    statuses: dict[str, str],
    schema: GameDataSchema,
    joined: Collection[str] = (),
    chances: dict[str, float] | None = None,
    positions: dict[str, Position] | None = None,
) -> list[TeamMate]:
    """Return the team mates before 1 game.

    played holds the played games of each player before the day, oldest first, and averages his decayed averages.
    team_days holds the days of the last games of the team in the season. statuses comes from the injury report,
    chances from the classifier and positions from the raw players table.
    """
    mates = []
    chances, positions = chances or {}, positions or {}
    for player_id, games in played.items():
        last_day = games["game_date"].iloc[-1]
        listed = bool(team_days) and games["team_id"].iloc[-1] == team_id and last_day >= min(team_days)
        if listed or player_id in joined:
            missed = sum(day > last_day for day in team_days)
            mates.append(
                TeamMate(
                    player_id,
                    usual_minutes(averages[player_id], schema),
                    statuses.get(player_id),
                    missed,
                    player_id in joined,
                    chances.get(player_id),
                    usual_stat(averages[player_id], "field_goals_attempted", schema),
                    start_share(past_games(games)),
                    positions.get(player_id, ANY_POSITION),
                    set(zip(games["game_id"], games["team_id"], strict=True)),
                )
            )
    return mates


def back_to_back(team_days: list[pd.Timestamp], day: pd.Timestamp) -> bool:
    """Return whether the team played the day before. team_days holds the days of its last games."""
    return bool(team_days) and (day - max(team_days)).days == 1


class TeamMatesTable:
    """The team mates of each team while the games of a table go by, day by day. It follows read_team_mates."""

    def __init__(
        self,
        injury_reports: pd.DataFrame,
        chances: dict[tuple[str, str, str], float],
        positions: dict[str, Position],
    ) -> None:
        lines = zip(
            injury_reports["game_id"],
            injury_reports["team_id"],
            injury_reports["person_id"],
            injury_reports["status"],
            strict=True,
        )
        self._statuses = {(game_id, team_id, person_id): status for game_id, team_id, person_id, status in lines}
        self._chances = chances
        self._positions = positions
        self._games = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))  # (team, season): the players of each game
        self._last_days = {}  # team: the day of its last game
        self._last_team = {}
        self._usual = {}  # player: his usual minutes, his usual shots and his share of starts
        self._played = defaultdict(set)  # player: the (game, team) of each game

    def before(self, game_id: str, team_id: str, season_start: int) -> list[TeamMate]:
        """Return the team mates before a game. An earlier game of the same day must not be in the table yet."""
        games = self._games[(team_id, season_start)]
        missed = {}
        for age, players in enumerate(reversed(games)):
            for player_id in players:
                missed.setdefault(player_id, age)
        mates = []
        for player_id, missed_games in missed.items():
            if self._last_team[player_id] != team_id:
                continue
            minutes, shots, starts = self._usual[player_id]
            key = (game_id, team_id, player_id)
            mates.append(
                TeamMate(
                    player_id,
                    minutes,
                    self._statuses.get(key),
                    missed_games,
                    chance=self._chances.get(key),
                    usual_shots=shots,
                    start_share=starts,
                    position=self._positions.get(player_id, ANY_POSITION),
                    played=self._played[player_id],
                )
            )
        return mates

    def back_to_back(self, team_id: str, day: pd.Timestamp) -> bool:
        return team_id in self._last_days and (day - self._last_days[team_id]).days == 1

    def add(
        self, game_id: str, team_id: str, season_start: int, day: pd.Timestamp, usual: dict[str, tuple[float, ...]]
    ) -> None:
        """Count 1 more game of a team. usual holds the usual minutes, shots and starts of each player after the game."""
        self._games[(team_id, season_start)].append(set(usual))
        self._last_days[team_id] = day
        for player_id, values in usual.items():
            self._last_team[player_id] = team_id
            self._usual[player_id] = values
            self._played[player_id].add((game_id, team_id))


def build_player_features(
    player_games: pd.DataFrame,
    games: pd.DataFrame,
    injury_reports: pd.DataFrame,
    schema: GameDataSchema,
    play_chances: pd.DataFrame | None = None,
    positions: dict[str, Position] | None = None,
) -> pd.DataFrame:
    """Return one row for each game that a player played. A result only counts for games on later days.

    play_chances is the table with the chance to play of each listed player. positions comes from position_shares.
    """
    data = player_games.merge(
        games[["game_id", "game_date", "season_start", "home_team_id", "away_team_id"]],
        on="game_id",
        validate="many_to_one",
    )
    data = data[data["minutes"] > 0]
    targets = schema.player_targets
    positions = positions or {}
    histories = defaultdict(lambda: deque(maxlen=max(schema.player_windows)))
    averages = defaultdict(lambda: DecayedAverages(schema))
    last_games = defaultdict(lambda: deque(maxlen=LAST_GAMES))
    team_mates = TeamMatesTable(injury_reports, chances_by_player(play_chances), positions)
    allowed = PointsAllowed()
    games_of_day = {day: of_day.to_dict("records") for day, of_day in games.groupby("game_date")}
    rows = []
    for day, daily in data.sort_values(["game_date", "game_id", "player_id"]).groupby("game_date", sort=True):
        players = daily.to_dict("records")
        before = {
            (game["game_id"], team_id): GameBefore(
                day,
                team_id,
                int(team_id == game["home_team_id"]),
                team_mates.before(game["game_id"], team_id, game["season_start"]),
                team_mates.back_to_back(team_id, day),
                allowed.factor(opponent_id, game["season_start"]),
            )
            for game in games_of_day[day]
            for team_id, opponent_id in (
                (game["home_team_id"], game["away_team_id"]),
                (game["away_team_id"], game["home_team_id"]),
            )
        }
        for player in players:
            player_id = player["player_id"]
            history = histories[(player_id, player["season_start"])]
            if len(history) < schema.player_min_games or any(pd.isna(player[target]) for target in targets):
                continue
            row = {
                "game_id": player["game_id"],
                "player_id": player_id,
                "team_id": player["team_id"],
                "game_date": day,
                "season_start": player["season_start"],
                **feature_row(
                    player_id,
                    positions.get(player_id, ANY_POSITION),
                    history,
                    last_games[player_id],
                    averages[player_id].values(),
                    before[(player["game_id"], player["team_id"])],
                    schema,
                ),
            }
            row.update({target: float(player[target]) for target in targets})
            rows.append(row)
        # A result of this day cannot change the features of another game on this day.
        allowed.add_day(games_of_day[day])
        usual_after = defaultdict(dict)
        for player in players:
            player_id = player["player_id"]
            histories[(player_id, player["season_start"])].append(
                (day, [player[stat] for stat in schema.player_history]),
            )
            averages[player_id].add([player[stat] for stat in schema.player_decayed])
            last_games[player_id].append(past_game(player))
            after = averages[player_id].values()
            usual_after[(player["game_id"], player["team_id"], player["season_start"])][player_id] = (
                usual_minutes(after, schema),
                usual_stat(after, "field_goals_attempted", schema),
                start_share(last_games[player_id]),
            )
        for (game_id, team_id, season), usual in usual_after.items():
            team_mates.add(game_id, team_id, season, day, usual)
    columns = PLAYER_KEYS + schema.player_feature_columns + targets
    return pd.DataFrame(rows, columns=columns).astype(player_feature_dtypes(schema))


def chances_by_player(play_chances: pd.DataFrame | None) -> dict[tuple[str, str, str], float]:
    """Return the chance to play of each (game, team, player)."""
    if play_chances is None:
        return {}
    keys = zip(play_chances["game_id"], play_chances["team_id"], play_chances["player_id"], strict=True)
    return dict(zip(keys, play_chances["chance"].tolist(), strict=True))
