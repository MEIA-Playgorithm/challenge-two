"""Evaluate richer, earlier-player-only descriptors of reported absences."""

import argparse
import csv
import io
import itertools
import json
import zipfile
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from experiment_availability import STATUSES, load_snapshots
from experiment_results import load_games, mean, paired_uncertainty
from finetune_prediction import score
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

IMPACT = ["game_score", "plus_minus", "minutes", "stocks_minus_turnovers"]
NAMES = [f"diff_{status.lower()}_{metric}" for status in STATUSES for metric in IMPACT]
NAMES += [
    f"diff_out_{metric}_change{window}" for window in [5, 15] for metric in IMPACT
]


def load_player_impacts(archive, games):
    ids, groups = {g["id"] for g in games}, defaultdict(list)
    with archive.open(
        "csv/kaggle_eoinamoore_historical_nba/PlayerStatistics.csv"
    ) as stream:
        for r in csv.DictReader(io.TextIOWrapper(stream)):
            gid = r["gameId"].zfill(10)
            if gid not in ids:
                continue
            try:
                text = r["numMinutes"]
                duration = (
                    float(text.split(":")[0]) + float(text.split(":")[1]) / 60
                    if ":" in text
                    else float(text or 0)
                )
                if duration <= 0:
                    continue
                fields = [
                    "points",
                    "fieldGoalsMade",
                    "fieldGoalsAttempted",
                    "freeThrowsAttempted",
                    "freeThrowsMade",
                    "reboundsOffensive",
                    "reboundsDefensive",
                    "steals",
                    "assists",
                    "blocks",
                    "foulsPersonal",
                    "turnovers",
                ]
                pts, fg, fga, fta, ft, orb, drb, stl, ast, blk, pf, tov = [
                    float(r[k]) for k in fields
                ]
                value = (
                    pts
                    + 0.4 * fg
                    - 0.7 * fga
                    - 0.4 * (fta - ft)
                    + 0.7 * orb
                    + 0.3 * drb
                    + stl
                    + 0.7 * ast
                    + 0.7 * blk
                    - 0.4 * pf
                    - tov
                )
                pm = float(r["plusMinusPoints"] or 0)
            except ValueError:
                continue
            groups[gid].append(
                {
                    "id": r["personId"],
                    "team": r["playerteamId"],
                    "values": [value, pm, duration, stl + blk - tov],
                }
            )
    invalid = 0
    for players in groups.values():
        for team in {p["team"] for p in players}:
            total = sum(p["values"][2] for p in players if p["team"] == team)
            if not 200 <= total <= 420:
                invalid += 1
                for p in players:
                    if p["team"] == team:
                        p["values"][2] = 0.0
    return groups, invalid


def build_impacts(games, snapshots, player_games):
    histories, previous, burdens = defaultdict(list), {}, defaultdict(list)
    prior_season, output = None, {}
    for day, daily in itertools.groupby(games, key=lambda g: g["day"]):
        daily = list(daily)
        season = daily[0]["season"]
        if prior_season is not None and season != prior_season:
            previous = {
                p: [mean([r[i] for r in h[-20:]]) for i in range(4)]
                for p, h in histories.items()
            }
            histories, burdens = defaultdict(list), defaultdict(list)
        prior_season = season
        pending = []
        for g in daily:
            sides = []
            for side in ["home", "away"]:
                snapshot = snapshots.get((g["id"], g[side]))
                sums = {status: [0.0] * 4 for status in STATUSES}
                submitted = snapshot is not None and not snapshot["not_submitted"]
                if submitted:
                    if snapshot["timestamp"][:10] >= str(day):
                        raise ValueError("A current-day injury report is not allowed.")
                    for player in snapshot["players"]:
                        if player["status"] not in sums:
                            continue
                        h = histories.get(player["id"], [])
                        values = (
                            [mean([r[i] for r in h[-10:]]) for i in range(4)]
                            if h
                            else previous.get(player["id"])
                        )
                        if values:
                            sums[player["status"]] = [
                                a + b for a, b in zip(sums[player["status"]], values)
                            ]
                features = [v for status in STATUSES for v in sums[status]]
                for window in [5, 15]:
                    known = [r for r in burdens[g[side]][-window:] if r is not None]
                    features += [
                        v - mean([r[i] for r in known]) if submitted and known else 0.0
                        for i, v in enumerate(sums["Out"])
                    ]
                sides.append(features)
                pending.append((g[side], sums["Out"] if submitted else None))
            output[g["id"]] = [h - a for h, a in zip(*sides)]
        for team, burden in pending:
            burdens[team].append(burden)
        for g in daily:
            for player in player_games.get(g["id"], []):
                histories[player["id"]].append(player["values"])
    return output


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    root = args.root
    games = load_games(root / "data/csv/kaggle_eoinamoore_historical_nba/Games.csv")
    if args.impact_cache.exists():
        bundle = json.loads(args.impact_cache.read_text())
    else:
        with zipfile.ZipFile(root / "data/csv.zip") as archive:
            snapshots, _ = load_snapshots(archive, games)
            players, invalid = load_player_impacts(archive, games)
        bundle = {
            "features": build_impacts(games, snapshots, players),
            "invalid_minute_team_games": invalid,
        }
        args.impact_cache.write_text(json.dumps(bundle) + "\n")
    frame = pd.read_csv(
        args.cache, dtype={"game_id": str, "home_team_id": str, "away_team_id": str}
    )
    frame = frame[frame.season_start <= 2025].copy()
    for i, name in enumerate(NAMES):
        frame[name] = [bundle["features"][gid][i] for gid in frame.game_id]
    prior = json.loads((args.selected / "metrics.json").read_text())
    base = prior["groups"][prior["selected"]["spec"]["group"]]
    groups = {
        "out_impact": base + NAMES[:4],
        "dynamic_impact": base + NAMES[:4] + NAMES[16:],
        "all_impact": base + NAMES,
    }
    specs = [
        {"group": group, "c": c, "decay": decay}
        for group, c, decay in itertools.product(
            groups, [0.005, 0.02, 0.1, 1.0], [None, 730]
        )
    ]
    args.output.mkdir(parents=True)

    def fitted(spec, train):
        model = make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            StandardScaler(),
            LogisticRegression(C=spec["c"], max_iter=3000, random_state=42),
        )
        weights = None
        if spec["decay"]:
            days = (
                pd.to_datetime(train.game_date).max() - pd.to_datetime(train.game_date)
            ).dt.days
            weights = np.power(2, -days.to_numpy() / spec["decay"])
            weights *= len(weights) / weights.sum()
        return model.fit(
            train[groups[spec["group"]]],
            train.home_win.astype(int),
            logisticregression__sample_weight=weights,
        )

    candidates = []
    for i, spec in enumerate(specs):
        folds = []
        for season in [2023, 2024]:
            train, valid = (
                frame[frame.season_start < season],
                frame[frame.season_start == season],
            )
            model = fitted(spec, train)
            folds.append(
                score(
                    valid.home_win,
                    model.predict_proba(valid[groups[spec["group"]]])[:, 1],
                )
            )
        result = {
            "id": i,
            "spec": spec,
            "folds": folds,
            "validation_log_loss": float(np.mean([f["log_loss"] for f in folds])),
        }
        candidates.append(result)
        (args.output / "validation_progress.json").write_text(
            json.dumps(candidates, indent=2) + "\n"
        )
        print(json.dumps(result), flush=True)
    winner = min(candidates, key=lambda x: x["validation_log_loss"])
    train, test = frame[frame.season_start <= 2024], frame[frame.season_start == 2025]
    model = fitted(winner["spec"], train)
    p = model.predict_proba(test[groups[winner["spec"]["group"]]])[:, 1]
    old = pd.read_csv(
        root / "reports/result_prediction/test_predictions.csv", dtype={"game_id": str}
    ).set_index("game_id")
    if set(test.game_id) != set(old.index) or not np.array_equal(
        test.home_win.to_numpy(), old.loc[test.game_id, "home_win"].to_numpy()
    ):
        raise ValueError("Historical test identity mismatch.")
    original = old.loc[test.game_id, "probability_logistic_C0.1"].to_numpy()
    report = {
        "selected": winner,
        "candidates": candidates,
        "groups": groups,
        "test": {
            "candidate": score(test.home_win, p),
            "original": score(test.home_win, original),
        },
        "better_than_prior_on_validation": winner["validation_log_loss"]
        < prior["selected"]["validation_log_loss"],
        "invalid_minute_team_games": bundle["invalid_minute_team_games"],
        "production_model_replaced": False,
        "caveat": "Historical test already inspected. Selection uses earlier validation seasons only.",
    }
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    joblib.dump(
        {"model": model, "features": groups[winner["spec"]["group"]]},
        args.output / "model.joblib",
    )
    test[["game_id", "game_date", "home_team_id", "away_team_id", "home_win"]].assign(
        candidate_probability=p
    ).to_csv(args.output / "test_predictions.csv", index=False)
    rows = [
        {"game": {"y": int(r.home_win), "day": r.game_date}} for r in test.itertuples()
    ]
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(rows, p, original), indent=2) + "\n"
    )
    (args.output / "_SUCCESS").write_text(
        "Earlier player-impact absence descriptors evaluated.\n"
    )
    print(
        json.dumps(
            {
                k: report[k]
                for k in ["selected", "test", "better_than_prior_on_validation"]
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--selected", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--impact-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    with threadpool_limits(limits=2):
        run(parser.parse_args())
