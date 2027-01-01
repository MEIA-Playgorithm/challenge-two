"""Study if the players with a low chance play when few of their teammates are left.

Run it from the backend folder: python src/study_short_squad.py. The database must run, with the prepared tables. The
seasons before the test season choose the smallest squad (ai/prediction/player_description.py). The study saves
evidence/short_squad.json. See docs/AVAILABILITY.md.
"""

import json
from pathlib import Path

import pandas as pd

from db import connect, read_frame
from features.usual_rotation import PLAY_CHANCE
from settings import load_settings

OUTPUT = Path(__file__).parents[1] / "evidence" / "short_squad.json"
TEST_SEASON = 2025
SQUADS = (7, 8, 9)
QUERY = """
    SELECT chances.game_id, chances.team_id, chances.player_id, chances.chance, games.season_start,
           COALESCE(reports.status, '') AS status, COALESCE(box.minutes, 0) AS minutes
    FROM play_chances AS chances
    JOIN games ON games.game_id = chances.game_id
    LEFT JOIN injury_reports AS reports ON reports.game_id = chances.game_id
        AND reports.team_id = chances.team_id AND reports.person_id = chances.player_id
    LEFT JOIN player_games AS box ON box.game_id = chances.game_id AND box.player_id = chances.player_id
"""
DTYPES = {
    "game_id": "str",
    "team_id": "str",
    "player_id": "str",
    "chance": "float64",
    "season_start": "int64",
    "status": "str",
    "minutes": "float64",
}


def next_players(rows: pd.DataFrame, squad: int) -> pd.DataFrame:
    """Return the players that fill each squad up to the size: the best chances among the ones who are not Out."""
    team = ["game_id", "team_id"]
    counted = (rows["chance"] >= PLAY_CHANCE) & (rows["status"] != "Out")
    missing = squad - counted.groupby([rows["game_id"], rows["team_id"]]).transform("sum")
    spare = rows[~counted & (rows["status"] != "Out") & (missing > 0)].assign(missing=missing)
    spare = spare.sort_values(["chance", "player_id"], ascending=[False, True])
    return spare[spare.groupby(team).cumcount() < spare["missing"]]


def score(players: pd.DataFrame) -> dict[str, float]:
    played = players["minutes"] > 0
    return {
        "team_games": int(players.groupby(["game_id", "team_id"]).ngroups),
        "players": len(players),
        "chance": round(float(players["chance"].mean()), 3),
        "played": round(float(played.mean()), 3),
        "minutes_when_played": round(float(players.loc[played, "minutes"].mean()), 1),
    }


def main() -> None:
    with connect(load_settings().database) as conn:
        rows = read_frame(conn, QUERY, None, DTYPES)
    earlier = rows["season_start"] < TEST_SEASON
    results = {}
    for squad in SQUADS:
        added = next_players(rows, squad)
        before = added["season_start"] < TEST_SEASON
        results[str(squad)] = {
            "earlier seasons": score(added[before]),
            "test season": score(added[added["season_start"] == TEST_SEASON]),
            "seasons": {str(season): score(part) for season, part in added.groupby("season_start")},
        }
        print(squad, results[str(squad)]["earlier seasons"], results[str(squad)]["test season"])
    low = rows[earlier & (rows["chance"] < PLAY_CHANCE) & (rows["status"] != "Out")]
    results["every player under the limit, earlier seasons"] = score(low)
    OUTPUT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
