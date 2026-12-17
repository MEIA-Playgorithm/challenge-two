"""Build the features of each game from the games on earlier days. The targets are home_win and home_margin."""

from collections import defaultdict

import numpy as np
import pandas as pd

from config import GameDataSchema


def safe_ratio(a: float, b: float) -> float:
    return a / b if pd.notna(a) and pd.notna(b) and b > 0 else np.nan


def team_observation(team: dict, opponent: dict, won: int) -> dict:
    """Return the statistics of one team in one game."""
    own_possessions = (
        team["field_goals_attempted"]
        + 0.44 * team["free_throws_attempted"]
        - team["rebounds_offensive"]
        + team["turnovers"]
    )
    opponent_possessions = (
        opponent["field_goals_attempted"]
        + 0.44 * opponent["free_throws_attempted"]
        - opponent["rebounds_offensive"]
        + opponent["turnovers"]
    )
    possessions = (own_possessions + opponent_possessions) / 2
    return {
        "opponent_id": team["opponent_team_id"],
        "win": float(won),
        "points_for": team["team_score"],
        "points_against": opponent["team_score"],
        "margin": team["team_score"] - opponent["team_score"],
        "assists": team["assists"],
        "rebounds": team["rebounds_total"],
        "turnovers": team["turnovers"],
        "fg_percentage": team["field_goals_percentage"],
        "three_percentage": team["three_pointers_percentage"],
        "ft_percentage": team["free_throws_percentage"],
        "effective_fg_percentage": safe_ratio(
            team["field_goals_made"] + 0.5 * team["three_pointers_made"],
            team["field_goals_attempted"],
        ),
        "offensive_rating": 100 * safe_ratio(team["team_score"], possessions),
        "defensive_rating": 100 * safe_ratio(opponent["team_score"], possessions),
    }


def summarize(history: list[dict], metrics: list[str]) -> dict:
    """Return the mean of each statistic over the last 5 games, the last 10 games and all games."""
    result = {}
    for window, observations in [("last5", history[-5:]), ("last10", history[-10:]), ("season", history)]:
        for metric in metrics:
            values = [observation[metric] for observation in observations if pd.notna(observation[metric])]
            result[f"{window}_{metric}"] = float(np.mean(values)) if values else np.nan
    return result


def previous_season_strength(histories: dict, season: int, team: str) -> tuple[float, float]:
    """Return the win share and the margin per game of the team in the previous season. NaN if it has no games."""
    history = histories.get((season - 1, team))
    if not history:
        return np.nan, np.nan
    return float(np.mean([game["win"] for game in history])), float(np.mean([game["margin"] for game in history]))


def opponent_adjusted_margin(histories: dict, margin_sums: dict, season: int, team: str) -> float:
    """Return the margin per game of the team plus the mean margin per game of its earlier opponents.

    Every game of the history is on an earlier day. The margins of the opponents are the ones before this day.
    The team has no value before its first game.
    """
    history = histories.get((season, team))
    if not history:
        return np.nan
    opponent_margins = [
        margin_sums[(season, game["opponent_id"])] / len(histories[(season, game["opponent_id"])]) for game in history
    ]
    return margin_sums[(season, team)] / len(history) + float(np.mean(opponent_margins))


def strength_differences(histories: dict, margin_sums: dict, season: int, home: str, away: str) -> dict:
    """Return the team strength columns of a game: the home value minus the away value."""
    home_win, home_margin = previous_season_strength(histories, season, home)
    away_win, away_margin = previous_season_strength(histories, season, away)
    return {
        "diff_previous_win": home_win - away_win,
        "diff_previous_margin": home_margin - away_margin,
        "diff_opponent_adjusted_margin": opponent_adjusted_margin(histories, margin_sums, season, home)
        - opponent_adjusted_margin(histories, margin_sums, season, away),
    }


def build_features(games: pd.DataFrame, team_games: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return one row for each game. A result only counts for games on later days.

    A game without the statistics of both teams is left out. A game without a score is not played yet: it has no home win.
    """
    games = games.sort_values(["game_date", "game_id"])
    statistics = {(row["game_id"], row["team_id"]): row for row in team_games.to_dict("records")}
    has_statistics = [
        (game_id, home) in statistics and (game_id, away) in statistics
        for game_id, home, away in zip(games["game_id"], games["home_team_id"], games["away_team_id"], strict=True)
    ]
    games = games[has_statistics]
    played = games["home_score"].notna()
    games = games.assign(
        home_win=(games["home_score"] > games["away_score"]).astype(float).where(played),
        home_margin=(games["home_score"] - games["away_score"]).astype(float).where(played),
    )
    histories = defaultdict(list)
    margin_sums = defaultdict(float)
    last_day = {}
    rows = []
    for day, daily in games.groupby("game_date", sort=True):
        season = int(daily["season_start"].iloc[0])
        pending = []
        for game in daily.to_dict("records"):
            home, away = game["home_team_id"], game["away_team_id"]
            home_history, away_history = histories[(season, home)], histories[(season, away)]
            home_summary, away_summary = (
                summarize(home_history, schema.metrics),
                summarize(away_history, schema.metrics),
            )
            row = {
                key: game[key]
                for key in ("game_id", "season_start", "home_team_id", "away_team_id", "home_win", "home_margin")
            }
            row.update(
                game_date=day,
                home_games_played=len(home_history),
                away_games_played=len(away_history),
            )
            row.update({"diff_" + key: home_summary[key] - away_summary[key] for key in home_summary})
            row.update(strength_differences(histories, margin_sums, season, home, away))
            for side, team in [("home", home), ("away", away)]:
                days = (day - last_day[team]).days if team in last_day else None
                row[side + "_rest_days"] = min(days, 14) if days is not None else np.nan
                row[side + "_back_to_back"] = int(days == 1) if days is not None else np.nan
            rows.append(row)
            if pd.notna(game["home_win"]):
                pending.append(game)
        # A result of this day cannot change the features of another game on this day.
        for game in pending:
            game_id, home, away, won = game["game_id"], game["home_team_id"], game["away_team_id"], game["home_win"]
            home_stats, away_stats = statistics[(game_id, home)], statistics[(game_id, away)]
            home_observation = team_observation(home_stats, away_stats, won)
            away_observation = team_observation(away_stats, home_stats, 1 - won)
            histories[(season, home)].append(home_observation)
            histories[(season, away)].append(away_observation)
            margin_sums[(season, home)] += home_observation["margin"]
            margin_sums[(season, away)] += away_observation["margin"]
            last_day[home] = last_day[away] = day
    features = pd.DataFrame(rows, columns=list(schema.features))
    return features.astype(schema.features)


def add_plan_differences(
    features: pd.DataFrame, player_features: pd.DataFrame, weights: dict[str, float]
) -> pd.DataFrame:
    """Fill diff_plan: the expected production of the home players minus the one of the away players.

    The expected production of a player is the weighted production per minute of the last 10 games times the mean
    minutes of those games, so it uses earlier games only. A team counts the players with a player feature row.
    A game without player rows for both teams keeps an empty diff_plan.
    """
    production = sum(weight * player_features[f"{stat}_last10"] for stat, weight in weights.items())
    team_plans = (
        player_features.assign(plan=production.where(player_features["minutes_last10"] > 0))
        .groupby(["game_id", "team_id"])["plan"]
        .sum(min_count=1)
    )
    home = team_plans.reindex(pd.MultiIndex.from_arrays([features["game_id"], features["home_team_id"]]))
    away = team_plans.reindex(pd.MultiIndex.from_arrays([features["game_id"], features["away_team_id"]]))
    return features.assign(diff_plan=home.to_numpy() - away.to_numpy())


def build_fixture_features(
    history: pd.DataFrame,
    team_games: pd.DataFrame,
    fixtures: pd.DataFrame,
    schedule: pd.DataFrame,
    schema: GameDataSchema,
) -> pd.DataFrame:
    """Return one row for each fixture, from the games of the history only. A fixture has no home win.

    The history ends before the first fixture and holds the season of the fixtures and the season before it. The
    fixtures have no result, so they never change a rest day.
    The rest days of a team count the games of the schedule and the history, so they include the earlier fixtures
    and, for a season opener, the last game of the earlier season.
    """
    # build_features sets the rest days from played games only. A fixture has no result, so the rest days of the
    # fixtures are set below from the schedule, which includes the earlier fixtures.
    unplayed = fixtures.assign(home_score=np.nan, away_score=np.nan)
    features = build_features(pd.concat([history, unplayed], ignore_index=True), team_games, schema)
    features = features[features["game_id"].isin(fixtures["game_id"])].set_index("game_id", drop=False)
    # The schedule holds the season only. For an opener, the history gives the last game of an earlier season.
    played = pd.concat([schedule, history[["game_date", "home_team_id", "away_team_id"]]])
    for fixture in fixtures.to_dict("records"):
        for side, team in (("home", fixture["home_team_id"]), ("away", fixture["away_team_id"])):
            earlier = played[
                ((played["home_team_id"] == team) | (played["away_team_id"] == team))
                & (played["game_date"] < fixture["game_date"])
            ]
            days = (fixture["game_date"] - earlier["game_date"].max()).days
            features.loc[fixture["game_id"], f"{side}_rest_days"] = min(days, 14)
            features.loc[fixture["game_id"], f"{side}_back_to_back"] = int(days == 1)
    return features
