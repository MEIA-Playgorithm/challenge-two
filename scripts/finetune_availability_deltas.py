"""Compare current injury burden with the burden already reflected in recent form."""

import argparse
import itertools
import json
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from experiment_availability import AVAILABILITY_NAMES
from experiment_margin_ratings import RATING_NAMES
from experiment_results import FEATURE_NAMES, load_games, mean, paired_uncertainty
from finetune_prediction import score
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

BURDEN_METRICS = {
    "out_points": [1],
    "out_rebounds": [2],
    "out_assists": [3],
    "out_doubtful_points": [1, 5],
    "questionable_points": [9],
}
DELTA_NAMES = [
    f"diff_{name}_change{window}" for window in [5, 15] for name in BURDEN_METRICS
]


def build_deltas(games, teams):
    history, previous_season, values = defaultdict(list), None, {}
    for day, daily in itertools.groupby(games, key=lambda g: g["day"]):
        daily = list(daily)
        season = daily[0]["season"]
        if previous_season is not None and season != previous_season:
            history = defaultdict(list)
        previous_season = season
        pending = []
        for g in daily:
            sides = []
            for side in ["home", "away"]:
                features = teams[g["id"]][side]
                current = [
                    sum(features[i] for i in indices)
                    for indices in BURDEN_METRICS.values()
                ]
                submitted = bool(features[16])
                h = history[g[side]]
                changes = []
                for window in [5, 15]:
                    available = [r for r in h[-window:] if r is not None]
                    for j, value in enumerate(current):
                        # No earlier submitted report means no measured change, not a zero-injury history.
                        changes.append(
                            value - mean([r[j] for r in available])
                            if submitted and available
                            else 0.0
                        )
                sides.append(changes)
                pending.append((g[side], current if submitted else None))
            values[g["id"]] = [h - a for h, a in zip(*sides)]
        for team, current in pending:
            history[team].append(current)
    return values


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    frame = pd.read_csv(
        args.cache, dtype={"game_id": str, "home_team_id": str, "away_team_id": str}
    )
    games = load_games(
        args.root / "data/csv/kaggle_eoinamoore_historical_nba/Games.csv"
    )
    teams = json.loads(
        (
            args.root / "data/processed/experiments/availability_midnight_v2.json"
        ).read_text()
    )["team_features"]
    delta = build_deltas(games, teams)
    for i, name in enumerate(DELTA_NAMES):
        frame[name] = [delta[gid][i] for gid in frame.game_id]
    core = ["history_" + x for x in FEATURE_NAMES] + RATING_NAMES
    groups = {
        "dynamic": core + AVAILABILITY_NAMES + DELTA_NAMES,
        "compact": core
        + AVAILABILITY_NAMES[:4]
        + AVAILABILITY_NAMES[16:]
        + DELTA_NAMES,
        "changes_only": core + AVAILABILITY_NAMES[16:] + DELTA_NAMES,
    }
    specs = [
        {"group": group, "c": c, "decay": decay, "kind": "logistic"}
        for group, c, decay in itertools.product(
            groups, [0.005, 0.02, 0.1, 1.0], [None, 730]
        )
    ]
    results, validation_predictions = [], {}
    args.output.mkdir(parents=True)

    def fitted(spec, train):
        model = make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            StandardScaler(),
            LogisticRegression(C=spec["c"], max_iter=3000, random_state=42),
        )
        weight = None
        if spec["decay"]:
            days = (
                pd.to_datetime(train.game_date).max() - pd.to_datetime(train.game_date)
            ).dt.days
            weight = np.power(2, -days.to_numpy() / spec["decay"])
            weight *= len(weight) / weight.sum()
        return model.fit(
            train[groups[spec["group"]]],
            train.home_win.astype(int),
            logisticregression__sample_weight=weight,
        )

    for i, spec in enumerate(specs):
        folds, predictions = [], []
        for season in [2023, 2024]:
            train, valid = (
                frame[frame.season_start < season],
                frame[frame.season_start == season],
            )
            model = fitted(spec, train)
            p = model.predict_proba(valid[groups[spec["group"]]])[:, 1]
            folds.append(score(valid.home_win, p))
            predictions.extend(p.tolist())
        result = {
            "id": i,
            "spec": spec,
            "folds": folds,
            "validation_log_loss": float(np.mean([f["log_loss"] for f in folds])),
        }
        results.append(result)
        validation_predictions[i] = predictions
        print(json.dumps(result), flush=True)
        (args.output / "validation_progress.json").write_text(
            json.dumps(results, indent=2) + "\n"
        )
    winner = min(results, key=lambda x: x["validation_log_loss"])
    train, test = frame[frame.season_start <= 2024], frame[frame.season_start == 2025]
    model = fitted(winner["spec"], train)
    p = model.predict_proba(test[groups[winner["spec"]["group"]]])[:, 1]
    # Thresholds are chosen from earlier validation only, with the probability model kept unchanged.
    validation = frame[frame.season_start.isin([2023, 2024])]
    vp = np.asarray(validation_predictions[winner["id"]])
    threshold_scores = [
        (t, float(np.mean((vp >= t) == validation.home_win.to_numpy())))
        for t in np.arange(0.40, 0.601, 0.005)
    ]
    threshold = max(threshold_scores, key=lambda item: (item[1], -abs(item[0] - 0.5)))[
        0
    ]
    original_rows = pd.read_csv(
        args.root / "reports/result_prediction/test_predictions.csv",
        dtype={"game_id": str},
    ).set_index("game_id")
    if set(test.game_id) != set(original_rows.index) or not np.array_equal(
        test.home_win.to_numpy(), original_rows.loc[test.game_id, "home_win"].to_numpy()
    ):
        raise ValueError("Historical test identity mismatch.")
    original = original_rows.loc[test.game_id, "probability_logistic_C0.1"].to_numpy()
    report = {
        "selected": winner,
        "candidates": results,
        "groups": groups,
        "test": {
            "candidate": score(test.home_win, p),
            "original": score(test.home_win, original),
        },
        "validated_threshold": float(threshold),
        "threshold_test_accuracy": float(
            np.mean((p >= threshold) == test.home_win.to_numpy())
        ),
        "threshold_validation_accuracy": max(x[1] for x in threshold_scores),
        "base_branch": "feature/ml-reports-api",
        "branch": "feature/finetune-prediction",
        "production_model_replaced": False,
        "caveat": "Historical test already inspected. Model and threshold chosen using only earlier validation seasons.",
    }
    joblib.dump(
        {
            "model": model,
            "features": groups[winner["spec"]["group"]],
            "threshold": float(threshold),
        },
        args.output / "model.joblib",
    )
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    validation[["game_id", "game_date", "home_win"]].assign(probability=vp).to_csv(
        args.output / "validation_predictions.csv", index=False
    )
    rows = [
        {"game": {"y": int(r.home_win), "day": r.game_date}} for r in test.itertuples()
    ]
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(rows, p, original), indent=2) + "\n"
    )
    test[["game_id", "game_date", "home_team_id", "away_team_id", "home_win"]].assign(
        candidate_probability=p
    ).to_csv(args.output / "test_predictions.csv", index=False)
    (args.output / "_SUCCESS").write_text(
        "Chronic absence deltas and validated threshold evaluated.\n"
    )
    print(
        json.dumps(
            {
                k: report[k]
                for k in [
                    "selected",
                    "test",
                    "validated_threshold",
                    "threshold_test_accuracy",
                ]
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    with threadpool_limits(limits=2):
        run(parser.parse_args())
