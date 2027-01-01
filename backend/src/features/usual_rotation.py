"""The usual rotation of a team and its production: the rule behind diff_plan and the win chance of a plan.

It also gives diff_impact: how the score moved with the players of the usual rotation on court.

It uses only what is known before the game: the players whose last game was for the team, and the injury report.
"""

from collections import defaultdict, deque

import numpy as np
import pandas as pd

# The injury report statuses of a player who does not play.
NOT_PLAYING = ("Out", "Doubtful")
# A player is listed for a game when his last game was for the team and is one of its last games.
ROSTER_TEAM_GAMES = 10
# The recent minutes and production of a player are the means of his last games of the season.
RECENT_GAMES = 10
ROTATION_PLAYERS = 10
LINEUP_PLAYERS = 5
TEAM_MINUTES = 240
# The impact of a player is his plus-minus for each minute, this season and the last one. A game of last season counts
# half. It starts as if he had played 500 minutes of a bench player who loses 1.5 points in 48 minutes. So a few lucky
# games do not make a star. See docs/MODELS.md.
LAST_SEASON_SHARE = 0.5
PRIOR_MINUTES = 500
PRIOR_IMPACT = -1.5 / 48
# A player who is not on the injury report and missed this many games in a row does not play. From 2020-21 to 2023-24,
# such a rotation player came back in 45% of the games after 2 missed games, and in 65% after 1.
ABSENT_GAMES = 2


# The app counts on a player from this chance to play. The classifier player_availability gives the chance. On 254 games
# of 2022-23 to 2024-25, this limit makes better plans than the 2 rules above. See docs/AVAILABILITY.md.
PLAY_CHANCE = 0.6


def is_absent(status: str | None, missed_games: int, chance: float | None = None) -> bool:
    """Return whether the app does not count on a player for a game.

    A player who is Out does not play. For the others, the chance of the classifier decides. Without a chance, the
    report decides, and then the games in a row that he missed.
    """
    if status == "Out":
        return True
    if chance is not None:
        return chance < PLAY_CHANCE
    return status in NOT_PLAYING or (status is None and missed_games >= ABSENT_GAMES)


def absent_players(injury_reports: pd.DataFrame, chances: pd.DataFrame) -> pd.DataFrame:
    """Return the players that the app does not count on, 1 row for each game_id, team_id and person_id.

    chances has the columns of the table play_chances. A reported player with no chance follows his status.
    """
    keys = ["game_id", "team_id", "person_id"]
    known = chances.rename(columns={"player_id": "person_id"})[[*keys, "chance"]]
    merged = injury_reports[[*keys, "status"]].merge(known, on=keys, how="outer")
    has_chance = merged["chance"].notna()
    absent = merged["status"].eq("Out") | (has_chance & (merged["chance"] < PLAY_CHANCE))
    absent |= ~has_chance & merged["status"].isin(NOT_PLAYING)
    return merged.loc[absent, keys]


def usual_production(players: list[tuple[float, float]]) -> float | None:
    """Return the production of the usual rotation in 240 minutes, or None with fewer than 5 players.

    players holds the recent minutes and the production in those minutes of each available player. The rotation is
    the 10 players with the most minutes, with their minutes scaled to add up to 240.
    """
    rotation = sorted(players, reverse=True)[:ROTATION_PLAYERS]
    minutes = sum(player_minutes for player_minutes, _ in rotation)
    if len(rotation) < LINEUP_PLAYERS or not minutes:
        return None
    return TEAM_MINUTES * sum(production for _, production in rotation) / minutes


def shrunk_impact(this_season: tuple[float, float], last_season: tuple[float, float]) -> float:
    """Return the plus-minus for each minute of a player. Each season holds his (minutes, plus-minus) so far."""
    minutes = this_season[0] + LAST_SEASON_SHARE * last_season[0]
    plus_minus = this_season[1] + LAST_SEASON_SHARE * last_season[1]
    return (plus_minus + PRIOR_MINUTES * PRIOR_IMPACT) / (minutes + PRIOR_MINUTES)


class SquadImpact:
    """The minutes and the plus-minus of each player so far, and the impact of a squad in points for each game."""

    def __init__(self) -> None:
        self._minutes = defaultdict(lambda: deque(maxlen=RECENT_GAMES))  # player: (season, minutes) of his last games
        self._totals = defaultdict(lambda: (0.0, 0.0))  # (player, season): the sums of the minutes and the plus-minus

    def add(self, player: str, season: int, minutes: float, plus_minus: float) -> None:
        self._minutes[player].append((season, minutes))
        total_minutes, total_plus_minus = self._totals[(player, season)]
        self._totals[(player, season)] = (total_minutes + minutes, total_plus_minus + plus_minus)

    def of(self, season: int, squad: set[str]) -> float | None:
        """Return the impact of the 10 players with the most minutes, or None with fewer than 5 players."""
        players = []
        for player in squad:
            recent = [minutes for of_season, minutes in self._minutes[player] if of_season >= season - 1]
            if recent:
                mean = sum(recent) / len(recent)
                impact = shrunk_impact(self._totals[(player, season)], self._totals[(player, season - 1)])
                players.append((mean, mean * impact))
        total = usual_production(players)
        # 5 players share each point of the score, so the sum over 240 minutes counts it 5 times.
        return None if total is None else total / LINEUP_PLAYERS


def difference(home: float | None, away: float | None) -> float:
    return np.nan if home is None or away is None else home - away


def add_plan_differences(
    features: pd.DataFrame,
    player_games: pd.DataFrame,
    games: pd.DataFrame,
    injury_reports: pd.DataFrame,
    weights: dict[str, float],
    min_games: int,
) -> pd.DataFrame:
    """Fill diff_plan, diff_missing and diff_impact, home minus away.

    They are the production of the usual rotation, the production of the missing players, and the impact of the squad.

    features holds the games to fill. player_games holds the box scores of the games in games. A box score counts only
    for games on later days. A player needs min_games games in the season. A team with fewer than 5 such players
    leaves diff_plan empty.
    The impact counts the reported players too: it says how good the squad is, and diff_missing says who is out tonight.
    So a change of the coach never moves it. It needs the box scores of the season before.
    """
    played = player_games[player_games["minutes"] > 0].merge(
        games[["game_id", "game_date", "season_start"]], on="game_id", validate="many_to_one"
    )
    production = sum(weight * played[stat].fillna(0) for stat, weight in weights.items())
    played = played.assign(production=production, plus_minus=played["plus_minus"].fillna(0)).sort_values(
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

    recent = defaultdict(lambda: deque(maxlen=RECENT_GAMES))  # (player, season): (minutes, production) of each game
    lineups = defaultdict(lambda: deque(maxlen=ROSTER_TEAM_GAMES))  # team: the players of each of its last games
    last_team = {}
    squads = SquadImpact()

    def listed_players(team_id: str) -> set[str]:
        return {player for lineup in lineups[team_id] for player in lineup if last_team[player] == team_id}

    def team_production(game: dict, team_id: str) -> tuple[float | None, float]:
        listed = listed_players(team_id)
        means = {
            player: (sum(m for m, _ in history) / len(history), sum(p for _, p in history) / len(history))
            for player in listed
            if len(history := recent.get((player, game["season_start"]), ())) >= min_games
        }
        absent = out[(game["game_id"], team_id)]
        usual = usual_production([mean for player, mean in means.items() if player not in absent])
        return usual, sum(production for player, (_, production) in means.items() if player in absent)

    differences, missing_differences, impact_differences = {}, {}, {}
    for day in sorted({*rows_of_day, *games_of_day}):
        for game in games_of_day[day]:
            home, home_missing = team_production(game, game["home_team_id"])
            away, away_missing = team_production(game, game["away_team_id"])
            missing_differences[game["game_id"]] = home_missing - away_missing
            differences[game["game_id"]] = difference(home, away)
            impact_differences[game["game_id"]] = difference(
                *(squads.of(game["season_start"], listed_players(game[f"{side}_team_id"])) for side in ("home", "away"))
            )
        # A result of this day cannot change the features of another game on this day.
        day_lineups = defaultdict(set)
        for row in rows_of_day[day]:
            day_lineups[(row.game_id, row.team_id)].add(row.player_id)
            recent[(row.player_id, row.season_start)].append((row.minutes, row.production))
            last_team[row.player_id] = row.team_id
            squads.add(row.player_id, row.season_start, row.minutes, row.plus_minus)
        for (_, team_id), players in day_lineups.items():
            lineups[team_id].append(players)
    return features.assign(
        diff_plan=features["game_id"].map(differences).astype(float),
        diff_missing=features["game_id"].map(missing_differences).astype(float),
        diff_impact=features["game_id"].map(impact_differences).astype(float),
    )
