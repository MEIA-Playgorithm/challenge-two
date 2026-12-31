"""The value of a player: the points that he moves the margin in 48 minutes, against a usual player of the league.

It has 3 parts: his plus-minus, his box score and his usual minutes. The game result model reads the value of the
players who can play (diff_lineup_value). The win chance of a plan, the trades and the rest nights use the same value,
so an absence, a plan and a trade have the same price. See docs/MODELS.md.
"""

from collections import defaultdict, deque
from dataclasses import dataclass

import pandas as pd

from features.usual_rotation import (
    LAST_SEASON_SHARE,
    NOT_PLAYING,
    RECENT_GAMES,
    ROSTER_TEAM_GAMES,
    TEAM_MINUTES,
    difference,
    shrunk_impact,
    usual_production,
)

GAME_MINUTES = 48
# The game score (John Hollinger) adds the good plays of a player and takes away the bad ones, in points. This version
# has no fouls and gives 1 weight to all rebounds.
GAME_SCORE = {
    "points": 1.0,
    "field_goals_made": 0.4,
    "field_goals_attempted": -0.7,
    "free_throws_made": 0.4,
    "free_throws_attempted": -0.4,
    "rebounds_total": 0.45,
    "steals": 1.0,
    "assists": 0.7,
    "blocks": 0.7,
    "turnovers": -1.0,
}
# The game score of a usual player in 1 minute, and the one of a bench player. Everybody starts as if he had played 300
# minutes as the bench player.
USUAL_GAME_SCORE = 0.4
PRIOR_GAME_SCORE = 0.33
PRIOR_SCORE_MINUTES = 300
# A coach gives more minutes to a better player, so the usual minutes say what the box score does not. 1 minute more
# than 24 is worth 0.5 points. Everybody starts as if he had played 5 games of 12 minutes.
MINUTE_VALUE = 0.5
USUAL_MINUTES = 24
PRIOR_GAMES = 5
PRIOR_GAME_MINUTES = 12


@dataclass(frozen=True)
class PlayerTotals:
    """The sums of a player over his games of 1 season so far."""

    games: int = 0
    minutes: float = 0.0
    plus_minus: float = 0.0
    game_score: float = 0.0

    def plus(self, minutes: float, plus_minus: float, score: float) -> "PlayerTotals":
        return PlayerTotals(
            self.games + 1, self.minutes + minutes, self.plus_minus + plus_minus, self.game_score + score
        )


def game_scores(player_games: pd.DataFrame) -> pd.Series:
    """Return the game score of each row of the box scores."""
    return sum(
        (weight * player_games[stat].fillna(0) for stat, weight in GAME_SCORE.items()),
        pd.Series(0.0, player_games.index),
    )


@dataclass(frozen=True)
class ValueParts:
    """The 3 parts of the value of a player, each in points of margin in 48 minutes."""

    plus_minus: float
    game_score: float
    minutes: float


def value_parts(now: PlayerTotals, last: PlayerTotals) -> ValueParts:
    """Return the parts of the value of a player from this season and the last one. A game of last season counts half."""
    impact = shrunk_impact((now.minutes, now.plus_minus), (last.minutes, last.plus_minus))
    minutes = now.minutes + LAST_SEASON_SHARE * last.minutes
    score = (now.game_score + LAST_SEASON_SHARE * last.game_score + PRIOR_SCORE_MINUTES * PRIOR_GAME_SCORE) / (
        minutes + PRIOR_SCORE_MINUTES
    )
    games = now.games + LAST_SEASON_SHARE * last.games
    usual = (minutes + PRIOR_GAMES * PRIOR_GAME_MINUTES) / (games + PRIOR_GAMES)
    return ValueParts(
        plus_minus=GAME_MINUTES * impact,
        game_score=GAME_MINUTES * (score - USUAL_GAME_SCORE),
        minutes=MINUTE_VALUE * (usual - USUAL_MINUTES),
    )


def player_value(now: PlayerTotals, last: PlayerTotals) -> float:
    """Return the points of margin of a player in 48 minutes, from this season and the last one."""
    parts = value_parts(now, last)
    return parts.plus_minus + parts.game_score + parts.minutes


def lineup_value(players: list[tuple[float, float]]) -> float:
    """Return the points of margin of a team: the (minutes, value) of each player. 5 players share the 48 minutes."""
    return sum(minutes * value for minutes, value in players) / TEAM_MINUTES


def usual_value(players: list[tuple[float, float]]) -> float | None:
    """Return the value of the usual rotation: the 10 players with the most (minutes, value), scaled to 240 minutes."""
    total = usual_production([(minutes, minutes * value) for minutes, value in players])
    return None if total is None else total / TEAM_MINUTES


def value_before(games: pd.DataFrame, season_start: int) -> float:
    """Return the value of a player from the box scores of his earlier games, which hold their season."""
    games = games[games["minutes"] > 0]
    scores = game_scores(games)
    seasons = []
    for season in (season_start, season_start - 1):
        rows = games["season_start"] == season
        sums = games.loc[rows, ["minutes", "plus_minus"]].sum()
        seasons.append(
            PlayerTotals(int(rows.sum()), float(sums["minutes"]), float(sums["plus_minus"]), float(scores[rows].sum()))
        )
    return player_value(*seasons)


class SquadValue:
    """The recent minutes and the value of each player while the games of a table go by, day by day."""

    def __init__(self) -> None:
        self._minutes = defaultdict(lambda: deque(maxlen=RECENT_GAMES))  # player: (season, minutes) of his last games
        self._totals = defaultdict(PlayerTotals)  # (player, season)

    def add(self, player: str, season: int, minutes: float, plus_minus: float, score: float) -> None:
        self._minutes[player].append((season, minutes))
        self._totals[(player, season)] = self._totals[(player, season)].plus(minutes, plus_minus, score)

    def of(self, season: int, squad: set[str]) -> float | None:
        """Return the value of the usual rotation of these players, or None with fewer than 5 players."""
        players = []
        for player in squad:
            recent = [minutes for of_season, minutes in self._minutes[player] if of_season >= season - 1]
            if recent:
                value = player_value(self._totals[(player, season)], self._totals[(player, season - 1)])
                players.append((sum(recent) / len(recent), value))
        return usual_value(players)


def add_lineup_value(
    features: pd.DataFrame, player_games: pd.DataFrame, games: pd.DataFrame, injury_reports: pd.DataFrame
) -> pd.DataFrame:
    """Fill diff_lineup_value, home minus away: the value of the usual rotation of the players who can play.

    features holds the games to fill. player_games holds the box scores of the games in games, with the season before.
    A box score counts only for games on later days. The listed players follow the rules of diff_plan.
    """
    played = player_games[player_games["minutes"] > 0].merge(
        games[["game_id", "game_date", "season_start"]], on="game_id", validate="many_to_one"
    )
    played = played.assign(game_score=game_scores(played), plus_minus=played["plus_minus"].fillna(0)).sort_values(
        ["game_date", "game_id"]
    )
    rows_of_day = defaultdict(list)
    for row in played.itertuples(index=False):
        rows_of_day[row.game_date].append(row)
    games_of_day = defaultdict(list)
    for game in features.to_dict("records"):
        games_of_day[game["game_date"]].append(game)
    missing = injury_reports[injury_reports["status"].isin(NOT_PLAYING)]
    out = defaultdict(set)
    for game_id, team_id, person_id in zip(missing["game_id"], missing["team_id"], missing["person_id"], strict=True):
        out[(game_id, team_id)].add(person_id)

    lineups = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))  # team: the players of each of its last games
    last_team = {}
    squads = SquadValue()

    def team_value(game: dict, team_id: str) -> float | None:
        listed = {player for lineup in lineups[team_id] for player in lineup if last_team[player] == team_id}
        return squads.of(game["season_start"], listed - out[(game["game_id"], team_id)])

    values = {}
    for day in sorted({*rows_of_day, *games_of_day}):
        for game in games_of_day[day]:
            values[game["game_id"]] = difference(
                team_value(game, game["home_team_id"]), team_value(game, game["away_team_id"])
            )
        # A result of this day cannot change the features of another game on this day.
        day_lineups = defaultdict(set)
        for row in rows_of_day[day]:
            day_lineups[(row.game_id, row.team_id)].add(row.player_id)
            last_team[row.player_id] = row.team_id
            squads.add(row.player_id, row.season_start, row.minutes, row.plus_minus, row.game_score)
        for (_, team_id), players in day_lineups.items():
            lineups[team_id].append(players)
    return features.assign(diff_lineup_value=features["game_id"].map(values).astype(float))
