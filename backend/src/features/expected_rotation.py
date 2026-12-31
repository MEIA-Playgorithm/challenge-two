"""What the team mates of tonight mean for the minutes of a player, and what the opponent means for his points.

It uses only what is known before the game: the earlier games, the injury report and the chances to play. The table of
the features, the page of a game and the leakage check all call rotation_inputs. See docs/MODELS.md.
"""

from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from itertools import groupby

import numpy as np
import pandas as pd

from features.usual_rotation import TEAM_MINUTES, is_absent

# These inputs change the statistics of a player only through his minutes, so only the minutes model reads them.
MINUTES_INPUTS = [
    "similar_minutes",
    "last_start",
    "bench_gap",
    "same_position_gap",
    "team_back_to_back",
    "play_chance",
    "back_to_back_minutes",
    "team_minutes",
]
# Statistics for each minute. Only the statistics model reads them, times the predicted minutes.
RATE_INPUTS = ["shots_rate", "free_throws_rate", "opponent_rate"]
ROTATION_COLUMNS = [*MINUTES_INPUTS, *RATE_INPUTS]

# The inputs look at this many last games of the player.
LAST_GAMES = 30
# A game loses half of its weight after 12 games, and after 3 games in the gaps.
LONG_DECAY = 12
SHORT_DECAY = 3
# A past game counts less when other team mates played. 8% of the team minutes in other hands divide its weight by 2.7.
OTHER_HANDS = 0.08
LEAST_WEIGHT = 1e-6
# The chance to play without a chance of the classifier: a player who should play, and one who should not.
LIKELY, UNLIKELY = 0.96, 0.03
# The chance of a player who is not on the list of his team yet, for example after a trade.
NEW_PLAYER_CHANCE = 0.8
# The minutes that both sides of the position gap start with, and the limits of the gap.
GAP_MINUTES = 8
GAP_LIMITS = (0.4, 2.5)
# The shots that the team mates of tonight take at least, and the limits of the ratio.
LEAST_SHOTS = 20
SHOTS_LIMITS = (0.5, 2.0)
# The box scores of 2021-22 name no starters. In the 2 seasons before it, 25 minutes tell a starter from a bench player
# for 81% of the players.
NO_STARTERS_SEASON = 2021
STARTER_MINUTES = 25
# The points allowed: a game loses half of its weight after 20 games, and each team starts with 2 games of 110 points.
OPPONENT_DECAY = 20
# The points allowed read the games of this season and of the 2 before it.
OPPONENT_SEASONS = 2
PRIOR_GAMES = 2
PRIOR_POINTS = 110

# The share of guard, forward and centre of a player.
Position = tuple[float, float, float]
ANY_POSITION: Position = (1 / 3, 1 / 3, 1 / 3)


@dataclass(frozen=True)
class PastGame:
    """1 played game of a player."""

    game_id: str
    team_id: str
    minutes: float
    started: bool
    free_throws: float


@dataclass(frozen=True)
class TeamMate:
    """What is known before a game about a player whose last game was for the team, in one of its last games.

    usual_minutes is the decayed average of his minutes. missed_games counts the games in a row that the team played
    without him. joined marks a player that the coach adds: he can play. chance comes from the classifier. played holds
    the (game, team) of each earlier game.
    """

    player_id: str
    usual_minutes: float
    status: str | None
    missed_games: int
    joined: bool = False
    chance: float | None = None
    usual_shots: float = 0.0
    start_share: float = 0.0
    position: Position = ANY_POSITION
    played: Collection[tuple[str, str]] = field(default_factory=set)

    def can_play(self) -> bool:
        return self.joined or not is_absent(self.status, self.missed_games)

    def play_chance(self) -> float:
        if self.status == "Out":
            return 0.0
        if self.chance is not None:
            return self.chance
        return LIKELY if self.can_play() else UNLIKELY


@dataclass(frozen=True)
class GameBefore:
    """A game of a team before it starts. opponent_factor is above 1 when the opponent allows many points."""

    day: pd.Timestamp
    team_id: str
    home: int
    team_mates: list[TeamMate]
    back_to_back: bool
    opponent_factor: float


@dataclass(frozen=True)
class PlayerForm:
    """The form of a player before a game: usual minutes, and shots and points for each minute over a long time."""

    minutes: float
    shots_rate: float
    points_rate: float


def past_games(games: pd.DataFrame) -> list[PastGame]:
    """Return the last games of a player from his played games, oldest first."""
    recent = games.tail(LAST_GAMES)
    columns = ["game_id", "team_id", "season_start", "minutes", "starting_position", "free_throws_attempted"]
    return [past_game(row) for row in recent[columns].to_dict("records")]


def past_game(row: dict) -> PastGame:
    """Return a game from its box score row. The starting position of a player from the bench is empty."""
    position, free_throws = row["starting_position"], row["free_throws_attempted"]
    if row["season_start"] == NO_STARTERS_SEASON:
        started = row["minutes"] >= STARTER_MINUTES
    else:
        started = isinstance(position, str) and position != ""
    return PastGame(
        row["game_id"], row["team_id"], float(row["minutes"]), started, 0.0 if pd.isna(free_throws) else free_throws
    )


def decay_weights(count: int, half_life: float) -> np.ndarray:
    """Return the weight of each of the last games, oldest first. They add up to 1."""
    weights = 0.5 ** (np.arange(count - 1, -1, -1) / half_life)
    return weights / weights.sum()


def start_share(games: Sequence[PastGame]) -> float:
    return float(decay_weights(len(games), LONG_DECAY) @ np.array([game.started for game in games], dtype=float))


def position_shares(players: pd.DataFrame) -> dict[str, Position]:
    """Return the position of each player from the flags of the raw players table."""
    shares = {}
    flags = players[["guard", "forward", "center"]].fillna(0).to_numpy(dtype=float)
    for player_id, row in zip(players["personId"], flags, strict=True):
        total = row.sum()
        shares[player_id] = tuple((row / total).tolist()) if total else ANY_POSITION
    return shares


def gap(before: float, tonight: float) -> float:
    low, high = GAP_LIMITS
    return min(max((GAP_MINUTES + before) / (GAP_MINUTES + tonight), low), high)


def rotation_inputs(
    player_id: str, position: Position, games: Sequence[PastGame], form: PlayerForm, game: GameBefore
) -> dict:
    """Return ROTATION_COLUMNS for 1 player before 1 game. games holds his last games, oldest first."""
    chance = next((mate.play_chance() for mate in game.team_mates if mate.player_id == player_id), NEW_PLAYER_CHANCE)
    recent = decay_weights(len(games), LONG_DECAY)
    here = [past for past in games if past.team_id == game.team_id]
    others = [mate for mate in game.team_mates if mate.player_id != player_id]
    row = {
        "similar_minutes": form.minutes,
        "last_start": float(games[-1].started),
        "bench_gap": 0.0,
        "same_position_gap": 1.0,
        "team_back_to_back": float(game.back_to_back),
        "play_chance": chance,
        "back_to_back_minutes": form.minutes * game.back_to_back,
        "team_minutes": minutes_with_team(games, game.team_id, form.minutes),
        "shots_rate": 0.0,
        "free_throws_rate": float(recent @ [past.free_throws for past in games])
        / max(1.0, float(recent @ [past.minutes for past in games])),
        "opponent_rate": (game.opponent_factor - 1) * form.points_rate,
    }
    if not here or not others:
        return row

    # Who of the team mates of tonight played in each of his games for the team?
    present = np.array([[(past.game_id, past.team_id) in mate.played for mate in others] for past in here], dtype=float)
    chances = np.array([mate.play_chance() for mate in others])
    minutes = np.array([mate.usual_minutes for mate in others])
    starts = np.array([mate.start_share for mate in others])
    shots = np.array([mate.usual_shots for mate in others])
    own = np.array(position)
    alike = np.array([mate.position for mate in others]) @ own / (own @ own)
    long, short = decay_weights(len(here), LONG_DECAY) @ present, decay_weights(len(here), SHORT_DECAY) @ present

    # The games with the same team mates as tonight count the most.
    different = np.abs(present - chances) @ minutes / TEAM_MINUTES
    ages = np.arange(len(here) - 1, -1, -1)
    weights = 0.5 ** (ages / LONG_DECAY) * np.exp(-different / OTHER_HANDS) + LEAST_WEIGHT
    row["similar_minutes"] = float(weights @ [past.minutes for past in here] / weights.sum())
    # A starter is missing: a player from the bench gets more minutes.
    row["bench_gap"] = (1 - start_share(games)) * float(short @ starts - chances @ starts)
    row["same_position_gap"] = gap(float(short @ (minutes * alike)), float(chances @ (minutes * alike)))
    low, high = SHOTS_LIMITS
    ratio = float(long @ shots) / max(LEAST_SHOTS, float(chances @ shots))
    row["shots_rate"] = (min(max(ratio, low), high) - 1) * form.shots_rate
    return row


def minutes_with_team(games: Sequence[PastGame], team_id: str, usual: float) -> float:
    """Return the decayed minutes since he joined the team, or his usual minutes when he has no game for it yet."""
    since = []
    for game in reversed(games):
        if game.team_id != team_id:
            break
        since.append(game.minutes)
    if not since:
        return usual
    return float(decay_weights(len(since), LONG_DECAY) @ since[::-1])


class PointsAllowed:
    """How many points each team allows, against the usual points of the teams that it met, day by day.

    A number uses the games of its season and of the season before. So the games of 3 seasons give every number of the
    last one, and the page of a game does not read the older ones.
    """

    def __init__(self) -> None:
        # (team, season): the points allowed, the usual points of its opponents, its own points and its games. A game
        # loses weight with the later games of the season.
        self._sums = defaultdict(lambda: np.zeros(4))
        self._games = defaultdict(int)
        self._keep = 0.5 ** (1 / OPPONENT_DECAY)

    def factor(self, team_id: str, season: int) -> float:
        allowed, usual, _, _ = self._totals(team_id, season)
        prior = PRIOR_GAMES * PRIOR_POINTS
        return float((allowed + prior) / (usual + prior))

    def add_day(self, games: Sequence[dict]) -> None:
        """Add the games of 1 day. A game has its season, and the IDs and the scores of the home and the away team."""
        rows = []
        for game in games:
            if pd.isna(game["home_score"]) or pd.isna(game["away_score"]):
                continue
            season = game["season_start"]
            home, away = game["home_team_id"], game["away_team_id"]
            home_usual, away_usual = self._usual_points(home, season), self._usual_points(away, season)
            rows.append(((home, season), [game["away_score"], away_usual, game["home_score"], 1.0]))
            rows.append(((away, season), [game["home_score"], home_usual, game["away_score"], 1.0]))
        for key, row in rows:
            self._sums[key] = self._sums[key] * self._keep + row
            self._games[key] += 1

    def _totals(self, team_id: str, season: int) -> np.ndarray:
        now, before = (team_id, season), (team_id, season - 1)
        return self._sums[now] + self._sums[before] * self._keep ** self._games[now]

    def _usual_points(self, team_id: str, season: int) -> float:
        _, _, points, games = self._totals(team_id, season)
        return points / games if games else PRIOR_POINTS


def points_allowed(games: pd.DataFrame) -> PointsAllowed:
    """Return the points allowed after all these games."""
    allowed = PointsAllowed()
    columns = ["game_date", "season_start", "home_team_id", "away_team_id", "home_score", "away_score"]
    records = games.sort_values(["game_date", "game_id"])[columns].to_dict("records")
    for _, of_day in groupby(records, key=lambda game: game["game_date"]):
        allowed.add_day(list(of_day))
    return allowed
