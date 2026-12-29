"""Pregame Elo state, updated only after every game of a calendar day."""

from collections import defaultdict

import pandas as pd

INITIAL_RATING = 1500.0
UPDATE_RATE = 20.0
HOME_ADVANTAGE = 65.0
SEASON_RETENTION = 0.75


def add_elo(features: pd.DataFrame) -> pd.DataFrame:
    """Append rating differences and probabilities, retaining the caller's row order.

    Missing fixture outcomes never change ratings. The 2019-20 Orlando bubble has no home advantage.
    """
    ratings, values = {}, {}
    previous_season = None
    for day, daily in features.sort_values(["game_date", "game_id"]).groupby("game_date", sort=True):
        if daily["season_start"].nunique() != 1:
            raise ValueError("a calendar day cannot belong to multiple seasons")
        season = int(daily["season_start"].iloc[0])
        if previous_season is not None and season != previous_season:
            ratings = {
                team: INITIAL_RATING + SEASON_RETENTION * (rating - INITIAL_RATING) for team, rating in ratings.items()
            }
        previous_season = season
        advantage = 0.0 if season == 2019 and str(day) >= "2020-07-30" else HOME_ADVANTAGE
        changes = defaultdict(float)
        for game in daily.to_dict("records"):
            home, away = game["home_team_id"], game["away_team_id"]
            difference = ratings.get(home, INITIAL_RATING) - ratings.get(away, INITIAL_RATING)
            probability = 1 / (1 + 10 ** (-(difference + advantage) / 400))
            values[game["game_id"]] = (difference, probability)
            if pd.notna(game["home_win"]):
                change = UPDATE_RATE * (game["home_win"] - probability)
                changes[home] += change
                changes[away] -= change
        for team, change in changes.items():
            ratings[team] = ratings.get(team, INITIAL_RATING) + change
    result = features.copy()
    result["diff_elo"] = [values[game][0] for game in result["game_id"]]
    result["elo_probability"] = [values[game][1] for game in result["game_id"]]
    return result
