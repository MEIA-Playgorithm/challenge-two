"""Prove on real games that the inputs of tonight do not use the results of tonight or later.

Run it from the backend folder: python src/study_no_future.py. The database must run, with the prepared tables. For
random days of the test season, it erases every box score, result and report of that day and later, and builds the inputs again. Each one
must be equal. It saves evidence/no_future.json. See docs/AVAILABILITY.md.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ai.training.evidence import SEED
from config import load_game_data_schema, load_split_seasons
from db import connect, read_frame
from features.availability_features import AVAILABILITY_FEATURES, availability_rows
from features.opening_squads import TeamLists, opening_squads
from features.player_value import add_lineup_value
from features.usual_rotation import absent_players
from preparation.clean_data import last_injury_reports, prepare_every_report
from preparation.raw_data_repository import RawDataRepository
from settings import load_settings
from study_player_value import NEW, read_tables

OUTPUT = Path(__file__).parents[1] / "evidence" / "no_future.json"
DAYS = 12
# The first game of a season takes the names of the players from the list of that game, so the first days are left out.
FIRST_DAY = 12
KEY = ["game_id", "team_id", "player_id"]
CHANCES = {"game_id": "str", "team_id": "str", "player_id": "str", "chance": "float64"}


def main() -> None:
    settings = load_settings()
    schema = load_game_data_schema(settings.config_file)
    season = load_split_seasons(settings.config_file).test_season
    games, box_scores, reports, stored = read_tables(schema, season - 2, season)
    with connect(settings.database) as conn:
        chances = read_frame(conn, "SELECT game_id, team_id, player_id, chance FROM play_chances", None, CHANCES)
    files = [schema.injury_reports_file.format(year=year) for year in range(season - 1, season + 2)]
    raw = RawDataRepository(settings.data_dir)
    every_report = pd.concat(prepare_every_report(raw.read(file, schema.raw_injury_reports), schema) for file in files)
    every_row = availability_rows(games, box_scores, reports, last_injury_reports(every_report, schema), season - 1)
    days = np.sort(games.loc[games["season_start"] == season, "game_date"].unique())[FIRST_DAY:]
    chosen = np.sort(np.random.default_rng(SEED).choice(days, DAYS, replace=False))
    results = []
    for day in chosen:
        past = games[games["game_date"] < day]
        known = games[games["game_date"] <= day]
        known = known.assign(
            home_score=known["home_score"].where(known["game_date"] < day),
            away_score=known["away_score"].where(known["game_date"] < day),
        )
        past_boxes = box_scores[box_scores["game_id"].isin(past["game_id"])]
        known_reports = reports[reports["game_id"].isin(known["game_id"])]
        final_reports = last_injury_reports(every_report[every_report["report_time"] < day], schema)
        rows = availability_rows(known, past_boxes, known_reports, final_reports, season - 1)
        again = rows[rows["game_date"] == day].set_index(KEY)[AVAILABILITY_FEATURES].sort_index()
        before = every_row[every_row["game_date"] == day].set_index(KEY)[AVAILABILITY_FEATURES].sort_index()
        tonight = stored[stored["game_date"] == day]
        lists = TeamLists(opening_squads(past, past_boxes, known_reports), known_reports)
        values = add_lineup_value(
            tonight.drop(columns=NEW), past_boxes, past, absent_players(known_reports, chances), lists
        )
        results.append(
            {
                "day": str(pd.Timestamp(day).date()),
                "players": len(before),
                "same_player_inputs": before.equals(again),
                "games": len(tonight),
                "same_team_values": bool(np.allclose(values[NEW], tonight[NEW], equal_nan=True)),
            }
        )
        print(results[-1])
    OUTPUT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
