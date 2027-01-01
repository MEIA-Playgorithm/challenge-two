"""The players of a team before a game. The page of a game (PlayerReader) and the win model follow the same rules.

Before the first game of a season, the last games of a team are from before the summer.

The names come from the list of players of the first game and from its injury report. A team names its players before the
season, so the names are known before the game. Nothing else of the first game is read: no minutes and no result.
"""

from collections import defaultdict, deque

import pandas as pd

from features.usual_rotation import ROSTER_TEAM_GAMES

SQUAD_TYPES = {"team_id": "str", "season_start": "int64", "player_id": "str"}

# (team, season): the players.
Squads = dict[tuple[str, int], set[str]]


def opening_squads(games: pd.DataFrame, player_games: pd.DataFrame, reports: pd.DataFrame) -> pd.DataFrame:
    """Return the players of each team before its first game of each season: team_id, season_start and player_id.

    A game with no list of players gives no row, even with a report. queries.OPENING_SQUADS is the same rule in SQL.
    """
    columns = ["game_id", "game_date", "season_start"]
    sides = pd.concat(
        [games[[*columns, f"{side}_team_id"]].set_axis([*columns, "team_id"], axis=1) for side in ("home", "away")]
    )
    first = sides.sort_values(["game_date", "game_id"]).drop_duplicates(["team_id", "season_start"])
    keys = ["game_id", "team_id"]
    named = first.merge(player_games[[*keys, "player_id"]], on=keys)
    reported = reports[[*keys, "person_id"]].rename(columns={"person_id": "player_id"})
    reported = named[[*keys, "season_start"]].drop_duplicates().merge(reported, on=keys)
    squads = pd.concat([named[list(SQUAD_TYPES)], reported[list(SQUAD_TYPES)]])
    return squads.drop_duplicates().sort_values(list(SQUAD_TYPES)).reset_index(drop=True)


def by_team(squads: pd.DataFrame) -> Squads:
    found: Squads = {}
    for team, season, player in zip(squads["team_id"], squads["season_start"], squads["player_id"], strict=True):
        found.setdefault((team, season), set()).add(player)
    return found


class TeamLists:
    """The players of each team while the games go by, day by day.

    A player is listed when his last game was for the team and is 1 of its last 10 games this season, with any minutes,
    or when he is on the injury report of the team for the game. Before the first game of a season, the opening squad
    takes the place of the last games. A season with no opening squad yet uses the end of the one before it.
    """

    def __init__(self, squads: pd.DataFrame, reports: pd.DataFrame) -> None:
        self._opening = by_team(squads)
        self._reported = defaultdict(set)
        for game_id, team_id, person_id in zip(
            reports["game_id"], reports["team_id"], reports["person_id"], strict=True
        ):
            self._reported[(game_id, team_id)].add(person_id)
        # (team, season): the players of each of its last games. player: his last team.
        self._lineups = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))
        self._last_team = {}

    def of(self, game_id: str, season: int, team_id: str) -> set[str]:
        if (team_id, season) in self._lineups:
            names = self._last_players(team_id, season)
        else:
            names = self._opening.get((team_id, season)) or self._last_players(team_id, season - 1)
        return names | self._reported.get((game_id, team_id), set())

    def _last_players(self, team_id: str, season: int) -> set[str]:
        lineups = self._lineups.get((team_id, season), ())
        return {player for lineup in lineups for player in lineup if self._last_team[player] == team_id}

    def add_day(self, rows: list[dict]) -> None:
        """Add the box score rows of a day. Each row has a game_id, a team_id, a season_start and a player_id."""
        lineups = defaultdict(set)
        for row in rows:
            lineups[(row["game_id"], row["team_id"], row["season_start"])].add(row["player_id"])
            self._last_team[row["player_id"]] = row["team_id"]
        for (_, team_id, season), players in lineups.items():
            self._lineups[(team_id, season)].append(players)
