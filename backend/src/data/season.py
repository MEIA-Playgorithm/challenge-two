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
