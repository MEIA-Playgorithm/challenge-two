"""Clean the raw tables.

Every table gets the same fixes: ids as text, a date at midnight, only regular season games, no row without an id
or a score, and one row for each game, team or player. The teams table holds one row for each franchise.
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
    # Completed NBA results have positive, unequal scores.
    games = games[(games["home_score"] > 0) & (games["away_score"] > 0) & (games["home_score"] != games["away_score"])]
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


def fill_team_ids(player_games: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Fill a missing team id and opponent id from the teams of the game, by the team name of the player.

    The source gives the team name but no team ids for the players of some seasons (all of 2021-22, half of 2000-01).
    A row whose team name is not the home or the away team of the game keeps its missing ids.
    """
    teams = (
        player_games[["game_id", "team_name"]]
        .merge(
            games[["game_id", "home_team_id", "home_team_name", "away_team_id", "away_team_name"]],
            on="game_id",
            how="left",
            validate="many_to_one",
        )
        .set_axis(player_games.index)
    )
    home = teams["team_name"] == teams["home_team_name"]
    away = teams["team_name"] == teams["away_team_name"]
    team = teams["home_team_id"].where(home, teams["away_team_id"].where(away))
    opponent = teams["away_team_id"].where(home, teams["home_team_id"].where(away))
    return player_games.assign(
        team_id=player_games["team_id"].fillna(team),
        opponent_team_id=player_games["opponent_team_id"].fillna(opponent),
    )


def prepare_player_games(raw: pd.DataFrame, games: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return the player rows of the regular season games. games is the prepared games table, for the missing team ids."""
    player_games = raw.rename(columns=schema.player_games_rename)
    player_games["game_id"] = clean_game_ids(player_games["game_id"])
    player_games["player_id"] = clean_ids(player_games["player_id"])
    player_games["team_id"] = clean_ids(player_games["team_id"])
    player_games["opponent_team_id"] = clean_ids(player_games["opponent_team_id"])
    player_games = fill_team_ids(player_games, games)
    player_games["minutes"] = player_games["minutes"].map(parse_minutes)
    player_games = player_games.dropna(subset=["game_id", "player_id", "team_id", "opponent_team_id"])
    player_games = player_games[player_games["game_id"].str.startswith("002")]
    player_games = player_games.drop_duplicates(["game_id", "player_id"])
    return player_games[list(schema.player_games)].astype(schema.player_games)


def prepare_schedule(raws: list[pd.DataFrame], schema: GameDataSchema) -> pd.DataFrame:
    """Return the regular season games of the schedule files.

    The time of a game is the wall clock time of the file. One file ends it with +00:00, but it holds US Eastern time
    like Games.csv, so the offset is cut. tip is the start time, HH:MM.
    """
    schedule = pd.concat([raw.rename(columns=schema.schedule_rename) for raw in raws])
    schedule["game_id"] = clean_game_ids(schedule["game_id"])
    schedule["home_team_id"] = clean_ids(schedule["home_team_id"])
    schedule["away_team_id"] = clean_ids(schedule["away_team_id"])
    start = pd.to_datetime(schedule["game_date"].str[:19], format="ISO8601", errors="coerce")
    schedule["game_date"] = start.dt.normalize()
    schedule["tip"] = start.dt.strftime("%H:%M")
    schedule = schedule.dropna(subset=["game_id", "game_date", "home_team_id", "away_team_id"])
    schedule = schedule[schedule["game_id"].str.startswith("002")].drop_duplicates("game_id")
    schedule["season_start"] = season_from_game_id(schedule["game_id"])
    return schedule[list(schema.schedule)].astype(schema.schedule)


def prepare_teams(raw: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return one row for each franchise: the row with the largest last season. The abbreviation has no spaces."""
    teams = raw.rename(columns=schema.teams_rename)
    teams["team_id"] = clean_ids(teams["team_id"])
    teams["abbr"] = teams["abbr"].str.strip()
    teams = teams.dropna(subset=["team_id"]).sort_values("seasonActiveTill")
    return teams.drop_duplicates("team_id", keep="last")[list(schema.teams)].astype(schema.teams)


def prepare_every_report(raw: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return the usable rows of one report file, from the reports of any time.

    A row is usable when it has a regular season game, a team and a status. A report row with no status (for example
    NOT YET SUBMITTED) is dropped. A row with no player id stays, because it still shows which report is the last one
    (last_injury_reports drops it).
    """
    reports = raw.rename(columns=schema.injury_reports_rename)
    reports["game_id"] = clean_game_ids(reports["game_id"])
    reports["team_id"] = clean_ids(reports["team_id"])
    reports["person_id"] = clean_ids(reports["person_id"])
    reports["game_date"] = pd.to_datetime(reports["game_date"], format="%Y-%m-%d", errors="coerce")
    reports["report_time"] = pd.to_datetime(reports["report_time"], format="ISO8601", errors="coerce")
    reports = reports.dropna(subset=["game_id", "game_date", "team_id", "status", "report_time"])
    reports = reports[reports["game_id"].str.startswith("002")]
    return reports[list(schema.injury_reports)].astype(schema.injury_reports)


def reports_of_the_day_before(reports: pd.DataFrame) -> pd.DataFrame:
    """Return the rows of the reports that the NBA published before the day of the game.

    report_time is US Eastern time, and the day of the game starts at 00:00 US Eastern, so a report is before the game
    when its time is earlier than the game date at 00:00.
    """
    return reports[reports["report_time"] < reports["game_date"]]


def prepare_injury_reports(raw: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return the usable rows of one report file, from the reports before the day of the game."""
    return reports_of_the_day_before(prepare_every_report(raw, schema))


def last_injury_reports(reports: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return the rows of the last report of each team in each game that have a player id, one row for each player.

    The last report is chosen before the rows with no player id are dropped.
    """
    last_time = reports.groupby(["game_id", "team_id"])["report_time"].transform("max")
    last = reports[(reports["report_time"] == last_time) & reports["person_id"].notna()]
    return last.drop_duplicates(["game_id", "team_id", "person_id"], keep="last")[list(schema.injury_reports)]


def injury_file_counts(season_start: int, raw: pd.DataFrame) -> dict[str, int]:
    """Count the rows of one report file: all rows, rows with a player name and rows with a player id."""
    return {
        "season": season_start,
        "rows": len(raw),
        "player_rows": int(raw["report_player_name"].notna().sum()),
        "matched_ids": int(raw["person_id"].notna().sum()),
    }


def injury_audit(counts: list[dict[str, int]], reports: pd.DataFrame, schema: GameDataSchema) -> pd.DataFrame:
    """Return the counts of the files with the number of games that have a report in the injury reports table."""
    audit = pd.DataFrame(counts, columns=["season", "rows", "player_rows", "matched_ids"])
    games = reports.groupby(season_from_game_id(reports["game_id"]))["game_id"].nunique()
    audit["games_with_report"] = audit["season"].map(games).fillna(0)
    return audit[list(schema.injury_audit)].astype(schema.injury_audit)
