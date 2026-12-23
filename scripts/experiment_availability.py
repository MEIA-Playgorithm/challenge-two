"""Evaluate strictly pre-day injury reports weighted by earlier player production."""

import argparse
import csv
import io
import itertools
import json
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from experiment_margin_ratings import RATING_NAMES, fit_coordinate, margin_features
from experiment_results import (
    FEATURE_NAMES,
    build_rows,
    load_games,
    mean,
    metrics,
    paired_uncertainty,
    predict,
)
from experiment_results_extended import TEAM_CODES

STATUSES = ["Out", "Doubtful", "Questionable", "Probable"]
AVAILABILITY_NAMES = [
    f"diff_{status.lower()}_{metric}"
    for status in STATUSES
    for metric in [
        "count",
        "historical_points",
        "historical_rebounds",
        "historical_assists",
    ]
]
AVAILABILITY_NAMES += [
    "home_report_submitted",
    "away_report_submitted",
    "diff_report_age_hours",
    "diff_unmatched_or_unseen_players",
]
TIME_SOURCE = "https://py.sportsdataverse.org/docs/nba/reference/loaders/stats#load_nba_stats_injury_report"


def load_snapshots(archive, games):
    lookup = {
        (str(g["day"]), TEAM_CODES[g["home"]], TEAM_CODES[g["away"]]): g for g in games
    }
    snapshots, audit = {}, defaultdict(int)
    for year in range(2020, max(g["season"] for g in games) + 2):
        name = f"csv/sportsdataverse_injuries/injury_report_{year}.csv"
        with archive.open(name) as stream:
            for row in csv.DictReader(io.TextIOWrapper(stream)):
                g = lookup.get(
                    (
                        row["game_date"][:10],
                        row["home_team_abbr"],
                        row["away_team_abbr"],
                    )
                )
                if g is None or row["team_id"] not in [g["home"], g["away"]]:
                    audit["unmatched_rows"] += 1
                    continue
                # Both fields are US Eastern wall time according to the provider.
                # Midnight avoids the source tip-time field's missing AM/PM information.
                timestamp = row["report_datetime"]
                if not timestamp or timestamp[:10] >= str(g["day"]):
                    audit["same_day_or_later_rows_excluded"] += 1
                    continue
                key = (g["id"], row["team_id"])
                latest = snapshots.get(key)
                if latest is None or timestamp > latest["timestamp"]:
                    latest = {
                        "timestamp": timestamp,
                        "players": [],
                        "not_submitted": False,
                    }
                    snapshots[key] = latest
                if timestamp == latest["timestamp"]:
                    if "NOT YET SUBMITTED" in row["reason"]:
                        latest["not_submitted"] = True
                    elif row["report_player_name"]:
                        latest["players"].append(
                            {
                                "id": row["person_id"],
                                "status": row["current_status"],
                                "method": row["match_method"],
                                "name": row["report_player_name"],
                            }
                        )
    audit["matched_team_snapshots"] = len(snapshots)
    print("Loaded pre-midnight injury snapshots:", dict(audit), flush=True)
    return snapshots, dict(audit)


def load_player_games(archive, games):
    valid = {g["id"]: g for g in games}
    players, seen = defaultdict(list), set()
    with archive.open(
        "csv/kaggle_eoinamoore_historical_nba/PlayerStatistics.csv"
    ) as stream:
        for row in csv.DictReader(io.TextIOWrapper(stream)):
            gid = row["gameId"].zfill(10)
            g = valid.get(gid)
            if g is None or row["playerteamId"] not in [g["home"], g["away"]]:
                continue
            key = (gid, row["personId"])
            if key in seen:
                raise ValueError(f"Duplicate player game: {key}")
            seen.add(key)
            try:
                points, rebounds, assists = (
                    float(row[k]) for k in ["points", "reboundsTotal", "assists"]
                )
            except ValueError:
                continue
            # A DNP supplies no observed appearance. Do not treat it as zero production.
            if row["comment"] and ("DNP" in row["comment"] or "DND" in row["comment"]):
                continue
            try:
                if float(row["numMinutes"] or 0) <= 0:
                    continue
            except ValueError:
                if ":" not in row["numMinutes"]:
                    continue
            players[gid].append(
                {"id": row["personId"], "values": [points, rebounds, assists]}
            )
    print("Loaded player appearances:", sum(map(len, players.values())), flush=True)
    return players


def availability_features(games, snapshots, player_games, team_output=None):
    histories, previous_season, previous = defaultdict(list), None, {}
    output, audit = {}, defaultdict(int)
    for day, daily in itertools.groupby(games, key=lambda g: g["day"]):
        daily = list(daily)
        season = daily[0]["season"]
        if previous_season is not None and season != previous_season:
            previous = {
                pid: [mean([r[i] for r in h[-20:]]) for i in range(3)]
                for pid, h in histories.items()
            }
            histories = defaultdict(list)
        previous_season = season
        for g in daily:
            sides = []
            for side in ["home", "away"]:
                snapshot = snapshots.get((g["id"], g[side]))
                if snapshot and snapshot["timestamp"][:10] >= str(day):
                    raise ValueError(
                        "An injury snapshot must precede the game calendar day."
                    )
                sums = {status: [0.0] * 4 for status in STATUSES}
                unmatched = 0
                if snapshot and not snapshot["not_submitted"]:
                    audit["submitted_team_games"] += 1
                    ids = set()
                    for player in snapshot["players"]:
                        pid, status = player["id"], player["status"]
                        identity = pid or player["name"]
                        if identity in ids:
                            raise ValueError("Duplicate player in an injury snapshot.")
                        ids.add(identity)
                        if status not in sums:
                            continue
                        sums[status][0] += 1
                        h = histories.get(pid, [])
                        values = (
                            [mean([r[i] for r in h[-10:]]) for i in range(3)]
                            if h
                            else previous.get(pid)
                        )
                        if values is None:
                            unmatched += 1
                            continue
                        for i, value in enumerate(values, 1):
                            sums[status][i] += value
                    age = (
                        datetime.combine(day, datetime.min.time())
                        - datetime.fromisoformat(snapshot["timestamp"])
                    ).total_seconds() / 3600
                else:
                    age = 0.0
                submitted = int(snapshot is not None and not snapshot["not_submitted"])
                sides.append(
                    [x for status in STATUSES for x in sums[status]]
                    + [submitted, age, unmatched]
                )
            h, a = sides
            if team_output is not None:
                team_output[g["id"]] = {"home": h, "away": a}
            output[g["id"]] = [u - v for u, v in zip(h[:16], a[:16])] + [
                h[16],
                a[16],
                h[17] - a[17],
                h[18] - a[18],
            ]
        # Current appearances are inaccessible while building every feature for this day.
        for g in daily:
            for player in player_games.get(g["id"], []):
                histories[player["id"]].append(player["values"])
    audit["game_count"] = len(output)
    return output, dict(audit)


def build_cached(args, games):
    if args.cache.exists():
        cached = json.loads(args.cache.read_text())
        if cached["game_ids"] != [g["id"] for g in games]:
            raise ValueError(
                "Availability cache game IDs changed. Choose a new cache path."
            )
        return cached
    with zipfile.ZipFile(args.archive) as archive:
        snapshots, audit = load_snapshots(archive, games)
        players = load_player_games(archive, games)
        team_features = {}
        features, feature_audit = availability_features(
            games, snapshots, players, team_features
        )
        sources = {
            i.filename: {"crc": i.CRC, "size": i.file_size}
            for i in archive.infolist()
            if "injury_report_" in i.filename
            or i.filename.endswith("/PlayerStatistics.csv")
        }
    cached = {
        "features": features,
        "team_features": team_features,
        "game_ids": [g["id"] for g in games],
        "audit": audit,
        "feature_audit": feature_audit,
        "sources": sources,
        "timestamp_source": TIME_SOURCE,
        "cutoff": "Strictly before game-day 00:00 US Eastern; no same-day injury reports.",
    }
    args.cache.parent.mkdir(parents=True, exist_ok=True)
    args.cache.write_text(json.dumps(cached) + "\n")
    return cached


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    games = load_games(args.input)
    cached = build_cached(args, games)
    rows = build_rows(games, alpha=0.08)
    power = margin_features(games)
    for row in rows:
        gid = row["game"]["id"]
        row["x"] += power[gid] + cached["features"][gid]
    groups = {
        "counts": list(range(20)) + [20, 24, 28, 32, 36, 37, 38, 39],
        "out": list(range(24)) + list(range(36, 40)),
        "weighted": list(range(40)),
        "injury_only": list(range(14)) + list(range(20, 40)),
    }
    specs = [
        {"group": group, "penalty": penalty, "half_life": decay}
        for group, penalty, decay in itertools.product(
            groups, [0.005, 0.02], [None, 730]
        )
    ]
    results = []
    for i, spec in enumerate(specs):
        scores = []
        for season in [2023, 2024]:
            train = [r for r in rows if r["game"]["season"] < season]
            valid = [r for r in rows if r["game"]["season"] == season]
            model = fit_coordinate(
                train, groups[spec["group"]], spec["penalty"], spec["half_life"]
            )
            scores.append(metrics(valid, predict(model, valid)))
        result = {
            "id": i,
            "spec": spec,
            "folds": scores,
            "validation_log_loss": mean([s["log_loss"] for s in scores]),
        }
        results.append(result)
        print(json.dumps(result), flush=True)
    winner = min(results, key=lambda r: r["validation_log_loss"])
    train = [r for r in rows if r["game"]["season"] <= 2024]
    test = [r for r in rows if r["game"]["season"] == 2025]
    model = fit_coordinate(
        train,
        groups[winner["spec"]["group"]],
        winner["spec"]["penalty"],
        winner["spec"]["half_life"],
    )
    p = predict(model, test)
    original_rows = {r["game_id"]: r for r in csv.DictReader(args.baseline.open())}
    if set(original_rows) != {r["game"]["id"] for r in test} or any(
        int(original_rows[r["game"]["id"]]["home_win"]) != r["game"]["y"] for r in test
    ):
        raise ValueError("Historical test identity mismatch.")
    original = [
        float(original_rows[r["game"]["id"]]["probability_logistic_C0.1"]) for r in test
    ]
    summary = {
        "selected": winner,
        "candidates": results,
        "fitted_model": model,
        "feature_names": FEATURE_NAMES + RATING_NAMES + AVAILABILITY_NAMES,
        "test": {"candidate": metrics(test, p), "original": metrics(test, original)},
        "audit": cached["audit"],
        "feature_audit": cached["feature_audit"],
        "sources": cached["sources"],
        "timestamp_source": TIME_SOURCE,
        "cutoff": cached["cutoff"],
        "production_model_replaced": False,
        "caveat": "Historical test already inspected. Candidates selected using only earlier validation seasons.",
    }
    args.output.mkdir(parents=True)
    (args.output / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(test, p, original), indent=2) + "\n"
    )
    with (args.output / "test_predictions.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "game_id",
                "game_date",
                "home_team_id",
                "away_team_id",
                "home_win",
                "candidate_probability",
            ]
        )
        for r, probability in zip(test, p):
            g = r["game"]
            writer.writerow(
                [g["id"], g["day"], g["home"], g["away"], g["y"], probability]
            )
    (args.output / "_SUCCESS").write_text("Pregame availability experiment complete.\n")
    print(
        json.dumps({"selected": winner, "test": summary["test"]}, indent=2), flush=True
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("data/csv/kaggle_eoinamoore_historical_nba/Games.csv"),
    )
    parser.add_argument("--archive", type=Path, default=Path("data/csv.zip"))
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("reports/result_prediction/test_predictions.csv"),
    )
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path("data/processed/experiments/availability_midnight_v1.json"),
    )
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
