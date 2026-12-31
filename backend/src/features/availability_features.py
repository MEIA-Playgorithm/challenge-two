"""The inputs of the model that says how likely a player is to play tonight.

They use only what is known the day before: the injury report that the app reads, the box scores of earlier days and
the earlier reports. The training builds all the rows at once and the app builds the ones of 1 game. Both use
availability_row, so the 2 sides cannot differ.
"""

from collections import defaultdict, deque
from dataclasses import dataclass

import numpy as np
import pandas as pd

from features.usual_rotation import RECENT_GAMES, ROSTER_TEAM_GAMES

QUESTIONABLE = "Questionable"
# A player with this status in the report of the last game of the team was in doubt or out.
IN_DOUBT = ("Out", "Doubtful", QUESTIONABLE)
STATUSES = ("Out", "Doubtful", QUESTIONABLE, "Probable", "Available")

# The inputs of the model.
AVAILABILITY_FEATURES = [
    *(f"status_{status.lower()}" for status in STATUSES),
    # He is not on the report of the team. All the inputs of the status are 0 when the team has no report yet.
    "not_listed",
    "reason_illness",
    "reason_rest",
    "reason_g_league",
    "missed_games",
    "missed_last",
    "missed_not_listed",
    "in_doubt_last_game",
    # He was in doubt or out for the last game of the team, and he is not on the new report.
    "cleared",
    "played_share_last10",
    "played_share_season",
    "recent_minutes",
    "last_minutes",
]

# The status and the reason of each player on the report of a team.
Report = dict[str, tuple[str, str | None]]


@dataclass(frozen=True)
class Side:
    """A team in a played game: the minutes of each player of the box score, and its report of the day before."""

    game_id: str
    day: pd.Timestamp
    season: int
    team: str
    box: dict[str, float]
    report: Report


@dataclass(frozen=True)
class TeamBefore:
    """A team before a game. days holds the days of its earlier games in the season, oldest first."""

    day: pd.Timestamp
    days: list[pd.Timestamp]
    has_report: bool


@dataclass(frozen=True)
class PlayerBefore:
    """A player before a game. recent_minutes holds the minutes of his last 10 games, oldest first.

    season_days holds the days of the games that he played this season. last_status is his status in the report of the
    last game of the team.
    """

    status: str | None
    reason: str | None
    last_status: str | None
    last_day: pd.Timestamp
    season_days: list[pd.Timestamp]
    recent_minutes: list[float]


def availability_row(team: TeamBefore, player: PlayerBefore) -> dict[str, float]:
    """Return the inputs of the model for 1 player, in the order of AVAILABILITY_FEATURES."""
    listed = player.status is not None
    reason = (player.reason or "").lower()
    last_days = team.days[-ROSTER_TEAM_GAMES:]
    missed = sum(day > player.last_day for day in last_days)
    in_doubt = player.last_status in IN_DOUBT
    played = set(player.season_days)
    values = [
        *(player.status == status for status in STATUSES),
        not listed and team.has_report,
        "illness; illness" in reason or "health and safety" in reason,
        "rest" in reason or "management" in reason or "maintenance" in reason,
        "g league" in reason,
        missed,
        missed > 0,
        0 if listed else missed,
        in_doubt,
        in_doubt and team.has_report and not listed,
        sum(day in played for day in last_days) / len(last_days) if last_days else np.nan,
        min(1.0, len(played) / len(team.days)) if team.days else np.nan,
        float(np.mean(player.recent_minutes)),
        player.recent_minutes[-1],
    ]
    return dict(zip(AVAILABILITY_FEATURES, map(float, values), strict=True))


class _History:
    """What is known so far, while the games go by in order of the day."""

    def __init__(self) -> None:
        self._boxes: dict[str, deque] = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))
        self._last_team: dict[str, str] = {}
        self._last_day: dict[str, pd.Timestamp] = {}
        self._minutes: dict[str, deque] = defaultdict(lambda: deque(maxlen=RECENT_GAMES))
        self._player_days: dict[tuple[str, int], list] = defaultdict(list)
        self._team_days: dict[tuple[str, int], list] = defaultdict(list)
        self._last_report: dict[tuple[str, int], Report] = {}

    def listed(self, side: Side) -> set[str]:
        """Return the players whose last box score was for the team, in its last 10 games. Only its last season counts.

        Before the first game of a season, they are the names on the list of that game (features/opening_squads.py).
        """
        team = side.team
        if side.box and not self._team_days[(team, side.season)]:
            return set(side.box)
        boxes = self._boxes[team]
        season = boxes[-1][0] if boxes else None
        players = {player for of_season, box in boxes if of_season == season for player in box}
        return {player for player in players if self._last_team[player] == team}

    def rows(self, side: Side) -> list[dict]:
        """Return the rows of the listed players of a team before the game."""
        key = (side.team, side.season)
        before = TeamBefore(side.day, self._team_days[key], bool(side.report))
        last_report = self._last_report.get(key, {})
        rows = []
        for player in sorted(self.listed(side) | side.report.keys()):
            if player not in self._last_day:
                continue
            status, reason = side.report.get(player, (None, None))
            facts = PlayerBefore(
                status,
                reason,
                last_report.get(player, (None, None))[0],
                self._last_day[player],
                self._player_days[(player, side.season)],
                list(self._minutes[player]),
            )
            rows.append(
                {
                    "game_id": side.game_id,
                    "game_date": side.day,
                    "season_start": side.season,
                    "team_id": side.team,
                    "player_id": player,
                    "status": status,
                    "played": float(side.box.get(player, 0.0) > 0),
                    **availability_row(before, facts),
                }
            )
        return rows

    def add(self, side: Side) -> None:
        """Add a played game."""
        for player, minutes in side.box.items():
            self._last_team[player] = side.team
            if minutes > 0:
                self._last_day[player] = side.day
                self._minutes[player].append(minutes)
                self._player_days[(player, side.season)].append(side.day)
        self._boxes[side.team].append((side.season, side.box))
        self._team_days[(side.team, side.season)].append(side.day)
        self._last_report[(side.team, side.season)] = side.report


def availability_rows(games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame) -> pd.DataFrame:
    """Return 1 row for each listed player of each game, with the inputs of the model and played.

    A listed player is one that the app lists: his last game was for the team, or he is on its report. He needs an
    earlier game with minutes. The result of a day never changes a row of the same day.
    """
    boxes: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    for row in player_games[["game_id", "team_id", "player_id", "minutes"]].fillna({"minutes": 0.0}).to_dict("records"):
        boxes[(row["game_id"], row["team_id"])][row["player_id"]] = row["minutes"]
    lines: dict[tuple[str, str], Report] = defaultdict(dict)
    for row in reports.to_dict("records"):
        reason = row["reason"] if pd.notna(row["reason"]) else None
        lines[(row["game_id"], row["team_id"])][row["person_id"]] = (row["status"], reason)

    days: dict[pd.Timestamp, list[Side]] = defaultdict(list)
    for game in games.sort_values(["game_date", "game_id"]).to_dict("records"):
        for team in (game["home_team_id"], game["away_team_id"]):
            key = (game["game_id"], team)
            days[game["game_date"]].append(
                Side(game["game_id"], game["game_date"], game["season_start"], team, boxes[key], lines[key])
            )
    known, rows = _History(), []
    for sides in days.values():
        for side in sides:
            rows += known.rows(side)
        for side in sides:
            known.add(side)
    return pd.DataFrame(rows)
