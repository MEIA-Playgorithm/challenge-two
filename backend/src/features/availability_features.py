"""The inputs of the model that says how likely a player is to play tonight.

They use only what is known the day before: the injury report that the app reads, the box scores, the results and the
reports of earlier days. The preparation builds the rows of every game with availability_row and stores them in the
table play_rows. The training and the chances of the app both read these rows, so the 2 sides cannot differ.
"""

import re
from collections import defaultdict, deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from features.usual_rotation import ABSENT_GAMES, RECENT_GAMES, ROSTER_TEAM_GAMES

STATUSES = ("Out", "Doubtful", "Questionable", "Probable", "Available")
# The place of a status in STATUSES says how likely he is to play. This one is for a player who is not on the report.
NOT_LISTED = float(len(STATUSES))

# A reason of the report that is no injury: the team saves him.
MANAGED = re.compile(r"manag|mainten|rest\b|load")

# The inputs of the model. docs/AVAILABILITY.md describes each one.
AVAILABILITY_FEATURES = [
    # The report of the day before. The level is the place in STATUSES. It is missing when the team has no report yet.
    "status_level",
    "same_reason",
    "reason_managed",
    # The last report of the last game of the team, also from the day of that game.
    "last_level",
    # How often such a player played so far: in the league, and how far he and his team are from it.
    "status_share",
    "status_share_player",
    "status_share_team",
    "back_to_back_share",
    # The games before.
    "missed_games",
    "absent_last",
    "days_since_game",
    "games_in_a_row",
    "bench_share_last10",
    "bench_last",
    "played_share_last10",
    "played_share_season",
    "career_games",
    # His minutes.
    "last_minutes",
    "minutes_last3",
    "minutes_season",
    "minutes_7_days",
    # The players of his team who are not out.
    "others_minutes",
    "rank_healthy",
    # The season of the team.
    "team_rest",
    "team_games",
    "gap_top10",
    "gap_top6",
]

# The days of rest and the days since his last game stop here: after them, more days say nothing more.
MAX_REST = 10
MAX_DAYS_SINCE = 400
SEASON_GAMES = 82
# A share of few games leans on what is usual: it counts as this number of usual games.
PRIOR_LEAGUE, PRIOR_PLAYER, PRIOR_TEAM = 1, 4, 15
# The usual share of a player on the second of 2 days in a row, and the value for the other games.
BACK_TO_BACK_USUAL, NO_BACK_TO_BACK = 0.9, 0.95
# The shares learn only from the players of the rotation.
ROTATION_MINUTES = 12
EASTERN_TEAMS = frozenset(
    f"16106127{number}" for number in (37, 38, 39, 41, 48, 49, 51, 52, 53, 54, 55, 61, 64, 65, 66)
)
# The places of the last team of the play-in and of the last team that goes straight to the playoffs.
PLAY_IN_PLACE, PLAYOFF_PLACE = 10, 6

# The status and the reason of each player on the report of a team.
Report = dict[str, tuple[str, str | None]]


@dataclass(frozen=True)
class Side:
    """A team in a played game: the minutes of each player of the box score, its reports and its result.

    report is the last one from before the day of the game. final_report is the last one of all, so only the later games
    may read it.
    """

    game_id: str
    day: pd.Timestamp
    season: int
    team: str
    box: dict[str, float]
    report: Report
    final_report: Report
    won: bool


@dataclass
class Share:
    """How many times something happened."""

    hits: float = 0.0
    times: int = 0

    def add(self, *, hit: bool) -> None:
        self.hits += hit
        self.times += 1

    def near(self, usual: float, weight: int) -> float:
        """Return the share. The usual share counts as weight more times."""
        return (self.hits + weight * usual) / (self.times + weight)


@dataclass(frozen=True)
class TeamBefore:
    """A team before a game. days holds the days of its earlier games in the season, oldest first.

    has_last_report says if its last game had a report. gap_top10 and gap_top6 say how far its share of wins is from the
    ones of these places of the conference, for each game that is left.
    """

    day: pd.Timestamp
    days: list[pd.Timestamp]
    has_report: bool
    has_last_report: bool
    gap_top10: float
    gap_top6: float


@dataclass(frozen=True)
class PlayerBefore:
    """A player before a game.

    last_status and last_reason are the ones of the last report of the last game of the team. season_days holds the days
    of the games that he played this season, and season_minutes their mean. recent holds the day and the minutes of his
    last 10 games, oldest first. lately holds what he did in the last 10 games of the team that listed him: PLAYED, BENCH
    or AWAY. The shares are the ones of the players with the same status (status_key).
    """

    status: str | None
    reason: str | None
    last_status: str | None
    last_reason: str | None
    season_days: list[pd.Timestamp]
    season_minutes: float
    recent: list[tuple[pd.Timestamp, float]]
    career_games: int
    games_in_a_row: int
    lately: list[str]
    league_share: Share
    player_share: Share
    team_share: Share
    back_to_back: Share
    others_minutes: float
    rank_healthy: int


PLAYED, BENCH, AWAY = "played", "bench", "away"


def level(status: str | None) -> float:
    return float(STATUSES.index(status)) if status in STATUSES else NOT_LISTED


def status_key(status: str | None, last_status: str | None, *, has_report: bool) -> str:
    """Return the group of players whose share is the usual one. With no report, the last status says more."""
    if status is not None:
        return status
    return "not listed" if has_report else f"no report, last {last_status}"


def missed_games(days: list[pd.Timestamp], last_day: pd.Timestamp) -> int:
    """Return how many of the last 10 games of the team he missed in a row. days are the ones of the team."""
    return sum(day > last_day for day in days[-ROSTER_TEAM_GAMES:])


def availability_row(team: TeamBefore, player: PlayerBefore) -> dict[str, float]:
    """Return the inputs of the model for 1 player, in the order of AVAILABILITY_FEATURES."""
    listed = player.status is not None
    reason = ((player.reason if listed else player.last_reason) or "").lower()
    last_day, last_minutes = player.recent[-1]
    last_days = team.days[-ROSTER_TEAM_GAMES:]
    played = set(player.season_days)
    missed = missed_games(team.days, last_day)
    rest = (team.day - team.days[-1]).days if team.days else MAX_REST
    usual = player.league_share.near(0.5, PRIOR_LEAGUE)
    values = [
        level(player.status) if listed or team.has_report else np.nan,
        listed and player.reason is not None and player.reason == player.last_reason,
        MANAGED.search(reason) is not None,
        level(player.last_status) if team.has_last_report else np.nan,
        usual,
        player.player_share.near(usual, PRIOR_PLAYER) - usual,
        player.team_share.near(usual, PRIOR_TEAM) - usual,
        player.back_to_back.near(BACK_TO_BACK_USUAL, PRIOR_PLAYER) if rest == 1 else NO_BACK_TO_BACK,
        missed,
        bool(player.lately) and player.lately[-1] == AWAY,
        min(MAX_DAYS_SINCE, (team.day - last_day).days),
        min(SEASON_GAMES, player.games_in_a_row),
        player.lately.count(BENCH) / max(1, len(player.lately)),
        bool(player.lately) and player.lately[-1] == BENCH,
        sum(day in played for day in last_days) / len(last_days) if last_days else np.nan,
        min(1.0, len(played) / len(team.days)) if team.days else np.nan,
        player.career_games,
        last_minutes,
        np.mean([minutes for _, minutes in player.recent[-3:]]),
        player.season_minutes,
        sum(minutes for day, minutes in player.recent if (team.day - day).days <= 7),
        player.others_minutes,
        player.rank_healthy,
        min(MAX_REST, rest),
        len(team.days),
        team.gap_top10,
        team.gap_top6,
    ]
    return dict(zip(AVAILABILITY_FEATURES, map(float, values), strict=True))


@dataclass
class _Player:
    """The games of a player so far."""

    last_team: str = ""
    career_games: int = 0
    games_in_a_row: int = 0
    recent: deque = field(default_factory=lambda: deque(maxlen=RECENT_GAMES))
    # season: the days and the minutes of the games that he played.
    days: dict[int, list] = field(default_factory=lambda: defaultdict(list))
    minutes: dict[int, list] = field(default_factory=lambda: defaultdict(list))
    back_to_back: Share = field(default_factory=Share)


@dataclass(frozen=True)
class _Listed:
    """A player that the app lists before a game. out says that he will surely not play."""

    player: str
    status: str | None
    reason: str | None
    last_status: str | None
    last_reason: str | None
    recent_minutes: float
    missed: int
    out: bool
    key: str


class _History:
    """What is known so far, while the games go by in order of the day. teams are all the teams of the league."""

    def __init__(self, teams: set[str]) -> None:
        self._conferences = [sorted(teams & EASTERN_TEAMS), sorted(teams - EASTERN_TEAMS)]
        self._boxes: dict[str, deque] = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))
        self._players: dict[str, _Player] = {}
        self._team_days: dict[tuple[str, int], list] = defaultdict(list)
        self._wins: dict[tuple[str, int], int] = defaultdict(int)
        self._last_report: dict[tuple[str, int], Report] = {}
        self._lately: dict[tuple[str, str], deque] = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))
        # The players that played, for each status: in the league, for each player and for each team.
        self._league_shares: dict[str, Share] = defaultdict(Share)
        self._player_shares: dict[tuple[str, str], Share] = defaultdict(Share)
        self._team_shares: dict[tuple[str, str], Share] = defaultdict(Share)
        # The listed players of the games of today, for add.
        self._listed: dict[tuple[str, str], list[_Listed]] = {}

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
        return {player for player in players if self._players[player].last_team == team}

    def _win_share(self, team: str, season: int) -> float:
        return self._wins[(team, season)] / max(1, len(self._team_days[(team, season)]))

    def _gap(self, team: str, season: int, place: int) -> float:
        """Return how far the team is from this place of its conference, for each game that is left."""
        conference = self._conferences[team not in EASTERN_TEAMS]
        shares = sorted((self._win_share(other, season) for other in conference), reverse=True)
        line = shares[place - 1] if len(shares) >= place else 0.5
        games = len(self._team_days[(team, season)])
        return (self._win_share(team, season) - line) * games / max(1, SEASON_GAMES - games)

    def _listed_players(self, side: Side) -> list[_Listed]:
        last_report = self._last_report.get((side.team, side.season), {})
        days = self._team_days[(side.team, side.season)]
        found = []
        for player in sorted(self.listed(side) | side.report.keys()):
            if player not in self._players or not self._players[player].recent:
                continue
            recent = self._players[player].recent
            status, reason = side.report.get(player, (None, None))
            last_status, last_reason = last_report.get(player, (None, None))
            missed = missed_games(days, recent[-1][0])
            unlisted_out = missed >= ABSENT_GAMES or (not side.report and last_status == "Out")
            out = status in ("Out", "Doubtful") or (status is None and unlisted_out)
            mean = float(np.mean([minutes for _, minutes in recent]))
            key = status_key(status, last_status, has_report=bool(side.report))
            found.append(_Listed(player, status, reason, last_status, last_reason, mean, missed, out, key))
        return found

    def rows(self, side: Side) -> list[dict]:
        """Return the rows of the listed players of a team before the game."""
        team, season = side.team, side.season
        before = TeamBefore(
            side.day,
            self._team_days[(team, season)],
            bool(side.report),
            bool(self._last_report.get((team, season))),
            self._gap(team, season, PLAY_IN_PLACE),
            self._gap(team, season, PLAYOFF_PLACE),
        )
        listed = self._listed_players(side)
        self._listed[(side.game_id, team)] = listed
        rows = []
        for one in listed:
            name, known = one.player, self._players[one.player]
            others = [other.recent_minutes for other in listed if not other.out and other.player != name]
            minutes = known.minutes[season]
            facts = PlayerBefore(
                status=one.status,
                reason=one.reason,
                last_status=one.last_status,
                last_reason=one.last_reason,
                season_days=known.days[season],
                season_minutes=float(np.mean(minutes)) if minutes else np.nan,
                recent=list(known.recent),
                career_games=known.career_games,
                games_in_a_row=known.games_in_a_row,
                lately=list(self._lately[(name, team)]),
                league_share=self._league_shares[one.key],
                player_share=self._player_shares[(name, one.key)],
                team_share=self._team_shares[(team, one.key)],
                back_to_back=known.back_to_back,
                others_minutes=sum(others),
                rank_healthy=sum(other > one.recent_minutes for other in others),
            )
            rows.append(
                {
                    "game_id": side.game_id,
                    "game_date": side.day,
                    "season_start": season,
                    "team_id": team,
                    "player_id": name,
                    "status": one.status,
                    "recent_minutes": one.recent_minutes,
                    "played": float(side.box.get(name, 0.0) > 0),
                    **availability_row(before, facts),
                }
            )
        return rows

    def _add_listed(self, side: Side) -> None:
        """Add who of the listed players played. A game before the first rows has none."""
        listed = self._listed.pop((side.game_id, side.team), [])
        days = self._team_days[(side.team, side.season)]
        second_day = bool(days) and (side.day - days[-1]).days == 1
        for one in listed:
            played = side.box.get(one.player, 0.0) > 0
            if one.recent_minutes >= ROTATION_MINUTES:
                self._league_shares[one.key].add(hit=played)
                self._player_shares[(one.player, one.key)].add(hit=played)
                self._team_shares[(side.team, one.key)].add(hit=played)
                if second_day and one.missed == 0:
                    self._players[one.player].back_to_back.add(hit=played)
            if not played:
                self._players[one.player].games_in_a_row = 0
            if one.player not in side.box:
                self._lately[(one.player, side.team)].append(AWAY)

    def add(self, side: Side) -> None:
        """Add a played game."""
        if side.box:
            self._add_listed(side)
        for name, minutes in side.box.items():
            player = self._players.setdefault(name, _Player())
            player.last_team = side.team
            self._lately[(name, side.team)].append(PLAYED if minutes > 0 else BENCH)
            if minutes > 0:
                player.career_games += 1
                player.games_in_a_row += 1
                player.recent.append((side.day, minutes))
                player.days[side.season].append(side.day)
                player.minutes[side.season].append(minutes)
        key = (side.team, side.season)
        self._boxes[side.team].append((side.season, side.box))
        self._team_days[key].append(side.day)
        self._wins[key] += side.won
        self._last_report[key] = side.final_report


def report_lines(reports: pd.DataFrame) -> dict[tuple[str, str], Report]:
    """Return the report of each team in each game."""
    lines: dict[tuple[str, str], Report] = defaultdict(dict)
    for row in reports.to_dict("records"):
        reason = row["reason"] if pd.notna(row["reason"]) else None
        lines[(row["game_id"], row["team_id"])][row["person_id"]] = (row["status"], reason)
    return lines


def availability_rows(
    games: pd.DataFrame,
    player_games: pd.DataFrame,
    reports: pd.DataFrame,
    final_reports: pd.DataFrame,
    first_season: int,
) -> pd.DataFrame:
    """Return 1 row for each listed player of each game from first_season, with the inputs of the model and played.

    A listed player is one that the app lists: his last game was for the team, or he is on its report. He needs an
    earlier game with minutes. The games of the seasons before first_season only give the history. reports holds the last
    report from before the day of each game, and final_reports the last one of all. The result and the final report of a
    day never change a row of the same day.
    """
    boxes: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    for row in player_games[["game_id", "team_id", "player_id", "minutes"]].fillna({"minutes": 0.0}).to_dict("records"):
        boxes[(row["game_id"], row["team_id"])][row["player_id"]] = row["minutes"]
    lines, final_lines = report_lines(reports), report_lines(final_reports)

    days: dict[pd.Timestamp, list[Side]] = defaultdict(list)
    for game in games.sort_values(["game_date", "game_id"]).to_dict("records"):
        margin = game["home_score"] - game["away_score"]
        for team, won in ((game["home_team_id"], margin > 0), (game["away_team_id"], margin < 0)):
            key = (game["game_id"], team)
            days[game["game_date"]].append(
                Side(
                    game["game_id"],
                    game["game_date"],
                    game["season_start"],
                    team,
                    boxes[key],
                    lines[key],
                    final_lines[key],
                    won,
                )
            )
    known, rows = _History({*games["home_team_id"], *games["away_team_id"]}), []
    for sides in days.values():
        for side in sides:
            if side.season >= first_season:
                rows += known.rows(side)
        for side in sides:
            known.add(side)
    return pd.DataFrame(rows)
