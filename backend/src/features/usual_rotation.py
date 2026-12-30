"""The usual rotation of a team and its production: the rule behind diff_plan and the win chance of a plan.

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


def add_plan_differences(
    features: pd.DataFrame,
    player_games: pd.DataFrame,
    games: pd.DataFrame,
    injury_reports: pd.DataFrame,
    weights: dict[str, float],
    min_games: int,
) -> pd.DataFrame:
    """Fill diff_plan and diff_missing: the production of the usual rotation and of the missing players, home minus away.

    features holds the games to fill. player_games holds the box scores of the games in games. A box score counts only
    for games on later days. A player needs min_games games in the season. A team with fewer than 5 such players
    leaves diff_plan empty.
    """
    played = player_games[player_games["minutes"] > 0].merge(
        games[["game_id", "game_date", "season_start"]], on="game_id", validate="many_to_one"
    )
    production = sum(weight * played[stat].fillna(0) for stat, weight in weights.items())
    played = played.assign(production=production).sort_values(["game_date", "game_id"])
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

    def team_production(game: dict, team_id: str) -> tuple[float | None, float]:
        listed = {player for lineup in lineups[team_id] for player in lineup if last_team[player] == team_id}
        means = {
            player: (sum(m for m, _ in history) / len(history), sum(p for _, p in history) / len(history))
            for player in listed
            if len(history := recent.get((player, game["season_start"]), ())) >= min_games
        }
        absent = out[(game["game_id"], team_id)]
        usual = usual_production([mean for player, mean in means.items() if player not in absent])
        return usual, sum(production for player, (_, production) in means.items() if player in absent)

    differences, missing_differences = {}, {}
    for day in sorted({*rows_of_day, *games_of_day}):
        for game in games_of_day[day]:
            home, home_missing = team_production(game, game["home_team_id"])
            away, away_missing = team_production(game, game["away_team_id"])
            missing_differences[game["game_id"]] = home_missing - away_missing
            differences[game["game_id"]] = np.nan if home is None or away is None else home - away
        # A result of this day cannot change the features of another game on this day.
        day_lineups = defaultdict(set)
        for row in rows_of_day[day]:
            day_lineups[(row.game_id, row.team_id)].add(row.player_id)
            recent[(row.player_id, row.season_start)].append((row.minutes, row.production))
            last_team[row.player_id] = row.team_id
        for (_, team_id), players in day_lineups.items():
            lineups[team_id].append(players)
    return features.assign(
        diff_plan=features["game_id"].map(differences).astype(float),
        diff_missing=features["game_id"].map(missing_differences).astype(float),
    )
