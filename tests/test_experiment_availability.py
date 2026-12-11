"""Verify report version selection and earlier-player-only injury weighting."""

import copy
import csv
import io
import sys
import unittest
import zipfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))

from experiment_availability import availability_features, load_snapshots


def game(identifier, day):
    return {
        "id": identifier,
        "day": date.fromisoformat(day),
        "season": 2023,
        "home": "1610612738",
        "away": "1610612747",
    }


class AvailabilityTests(unittest.TestCase):
    def test_out_player_is_weighted_only_by_earlier_appearances(self):
        games = [
            game("1", "2024-01-01"),
            game("2", "2024-01-02"),
            game("3", "2024-01-03"),
        ]
        snapshot = {
            "timestamp": "2024-01-01T18:00:00",
            "not_submitted": False,
            "players": [
                {"id": "101", "status": "Out", "name": "Player", "method": "exact"}
            ],
        }
        snapshots = {("2", "1610612738"): snapshot, ("3", "1610612738"): snapshot}
        players = {
            "1": [{"id": "101", "values": [25, 5, 6]}],
            "2": [{"id": "101", "values": [10, 4, 3]}],
        }
        changed = copy.deepcopy(players)
        changed["2"][0]["values"] = [1000, 100, 100]
        a, _ = availability_features(games, snapshots, players)
        b, _ = availability_features(games, snapshots, changed)
        self.assertEqual(a["2"], b["2"])
        self.assertEqual(a["2"][1], 25)
        self.assertNotEqual(a["3"], b["3"])

    def test_unknown_report_is_not_marked_as_submitted(self):
        features, _ = availability_features([game("1", "2024-01-01")], {}, {})
        self.assertEqual(features["1"][16:18], [0, 0])

    def test_same_day_snapshot_is_rejected(self):
        snapshots = {
            ("1", "1610612738"): {
                "timestamp": "2024-01-01T00:00:00",
                "not_submitted": False,
                "players": [],
            }
        }
        with self.assertRaises(ValueError):
            availability_features([game("1", "2024-01-01")], snapshots, {})

    def test_latest_pre_midnight_team_version_replaces_whole_snapshot(self):
        fields = [
            "game_date",
            "home_team_abbr",
            "away_team_abbr",
            "team_id",
            "report_datetime",
            "reason",
            "report_player_name",
            "person_id",
            "current_status",
            "match_method",
        ]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for year in range(2020, 2027):
                text = io.StringIO()
                writer = csv.DictWriter(text, fieldnames=fields)
                writer.writeheader()
                if year == 2024:
                    for timestamp, status in [
                        ("2024-01-01T12:00:00", "Out"),
                        ("2024-01-01T18:00:00", "Available"),
                        ("2024-01-02T10:00:00", "Out"),
                    ]:
                        writer.writerow(
                            {
                                "game_date": "2024-01-02",
                                "home_team_abbr": "BOS",
                                "away_team_abbr": "LAL",
                                "team_id": "1610612738",
                                "report_datetime": timestamp,
                                "reason": "Injury",
                                "report_player_name": "Player",
                                "person_id": "101",
                                "current_status": status,
                                "match_method": "exact",
                            }
                        )
                archive.writestr(
                    f"csv/sportsdataverse_injuries/injury_report_{year}.csv",
                    text.getvalue(),
                )
        buffer.seek(0)
        with zipfile.ZipFile(buffer) as archive:
            snapshots, _ = load_snapshots(archive, [game("1", "2024-01-02")])
        selected = snapshots["1", "1610612738"]
        self.assertEqual(selected["timestamp"], "2024-01-01T18:00:00")
        self.assertEqual(len(selected["players"]), 1)
        self.assertEqual(selected["players"][0]["status"], "Available")


if __name__ == "__main__":
    unittest.main()
