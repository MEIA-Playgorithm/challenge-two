"""Clean the raw tables.

Every table gets the same fixes: ids as text, a date at midnight, only regular season games, no row without an id
or a score, and one row for each game, team or player.
"""

import numpy as np
import pandas as pd

from config import GameDataSchema


def clean_ids(ids: pd.Series) -> pd.Series:
    """Return the ids as text of digits without a trailing '.0'. An id that is not a number is missing."""
    ids = ids.str.strip().str.replace(r"\.0+$", "", regex=True)
    return ids.where(ids.str.fullmatch(r"\d+"))


def clean_game_ids(ids: pd.Series) -> pd.Series:
    """Return the game ids with 10 digits."""
    return clean_ids(ids).str.zfill(10)


def season_from_game_id(game_ids: pd.Series) -> pd.Series:
    """Return the season start year. Game ids hold it in digits 4 and 5."""
    year = game_ids.str[3:5].astype(int)
    return year.where(year >= 46, year + 100) + 1900


def parse_minutes(value: str) -> float:
    """Return decimal minutes from "mm:ss" or a decimal number. Return NaN for a blank value."""
    if pd.isna(value) or not value.strip():
        return np.nan
    if ":" in value:
        minutes, seconds = value.split(":")
        return int(minutes) + int(seconds) / 60
    return float(value)


def prepare_games(raw: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    games = raw.rename(columns=schema.games_rename)
    games["game_id"] = clean_game_ids(games["game_id"])
    games["game_date"] = pd.to_datetime(games["game_date"], format="ISO8601", errors="coerce").dt.normalize()
    games["home_team_id"] = clean_ids(games["home_team_id"])
    games["away_team_id"] = clean_ids(games["away_team_id"])
    games = games.dropna(subset=["game_id", "game_date", "home_team_id", "away_team_id", "home_score", "away_score"])
    games = games[games["game_id"].str.startswith("002")].drop_duplicates("game_id")
    games["season_start"] = season_from_game_id(games["game_id"])
    return games[list(schema.games)].astype(schema.games)


def prepare_team_games(raw: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    team_games = raw.rename(columns=schema.team_games_rename)
    team_games["game_id"] = clean_game_ids(team_games["game_id"])
    team_games["team_id"] = clean_ids(team_games["team_id"])
    team_games["opponent_team_id"] = clean_ids(team_games["opponent_team_id"])
    team_games = team_games.dropna(subset=["game_id", "team_id", "opponent_team_id", "team_score"])
    team_games = team_games[team_games["game_id"].str.startswith("002")].drop_duplicates(["game_id", "team_id"])
    return team_games[list(schema.team_games)].astype(schema.team_games)


def prepare_player_games(raw: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    player_games = raw.rename(columns=schema.player_games_rename)
    player_games["game_id"] = clean_game_ids(player_games["game_id"])
    player_games["player_id"] = clean_ids(player_games["player_id"])
    player_games["team_id"] = clean_ids(player_games["team_id"])
    player_games["opponent_team_id"] = clean_ids(player_games["opponent_team_id"])
    player_games["minutes"] = player_games["minutes"].map(parse_minutes)
    player_games = player_games.dropna(subset=["game_id", "player_id", "team_id", "opponent_team_id"])
    player_games = player_games[player_games["game_id"].str.startswith("002")]
    player_games = player_games.drop_duplicates(["game_id", "player_id"])
    return player_games[list(schema.player_games)].astype(schema.player_games)
