from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class SeasonGame:
    game_id: str
    date: date
    home: bool
    opponent_id: str
    team_score: int
    opponent_score: int
    # The start time (HH:MM, US Eastern) from the schedule, or None when the schedule has no such game.
    tip: str | None
    overtime: bool


@dataclass(frozen=True)
class TeamName:
    city: str
    name: str
    abbr: str


@dataclass(frozen=True)
class TeamSeason:
    season_start: int
    team_id: str
    games: list[SeasonGame]
    teams: dict[str, TeamName]


@dataclass(frozen=True)
class RosterPlayer:
    player_id: str
    name: str
    position: str | None
    games: int
    starts: int
    minutes: float
    points: float
    rebounds: float
    assists: float
    last_game_date: date


@dataclass(frozen=True)
class TeamRoster:
    season_start: int
    team_id: str
    before: date
    players: list[RosterPlayer]


@dataclass(frozen=True)
class PlayerGame:
    """One game of the season in the box score of a player, seen from the team he played for."""

    game_id: str
    date: date
    team_id: str
    opponent_id: str | None
    home: bool | None
    team_score: int | None
    opponent_score: int | None
    start: bool
    # played is False for a box score row with no minutes (did not play); 0 minutes is a few seconds on the floor.
    played: bool
    minutes: float
    points: int
    rebounds: int
    assists: int


@dataclass(frozen=True)
class PlayerSeason:
    """Per game averages of one earlier regular season with one team. A traded player has a row for each team."""

    season_start: int
    team_id: str
    games: int
    minutes: float
    points: float
    rebounds: float
    assists: float
    fg_pct: float | None
    three_pct: float | None
    plus_minus: float


@dataclass(frozen=True)
class PlayerReport:
    """The line about the player in the last injury report of his team before a game."""

    game_id: str
    date: date
    status: str
    reason: str


@dataclass(frozen=True)
class PlayerHistory:
    """Everything known about a player before the day: this season game by game, earlier seasons, injury reports."""

    player_id: str
    name: str
    position: str | None
    birth: date | None
    age: int | None
    before: date
    season_start: int
    games: list[PlayerGame]
    seasons: list[PlayerSeason]
    reports: list[PlayerReport]
