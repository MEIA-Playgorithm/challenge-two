"""Compare library models on historical, box-score and pre-midnight injury features.

Run from feature/finetune-prediction. This script preserves all earlier outputs.
It selects by mean chronological validation log loss, never by test accuracy.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import zipfile
from importlib.metadata import version
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/challenge-two-matplotlib")

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from experiment_availability import AVAILABILITY_NAMES
from experiment_margin_ratings import RATING_NAMES, margin_features
from experiment_results import FEATURE_NAMES, build_rows, load_games, paired_uncertainty
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from train_results import FEATURES, build_features


def build_frame(root, cache):
    if cache.exists():
        return pd.read_csv(
            cache, dtype={"game_id": str, "home_team_id": str, "away_team_id": str}
        )
    games = load_games(root / "data/csv/kaggle_eoinamoore_historical_nba/Games.csv")
    ids = {g["id"] for g in games}
    participants = {g["id"]: {g["home"], g["away"]} for g in games}
    rename = {
        "gameId": "game_id",
        "teamId": "team_id",
        "teamScore": "team_score",
        "fieldGoalsAttempted": "field_goals_attempted",
        "fieldGoalsMade": "field_goals_made",
        "fieldGoalsPercentage": "field_goals_percentage",
        "threePointersMade": "three_pointers_made",
        "threePointersPercentage": "three_pointers_percentage",
        "freeThrowsAttempted": "free_throws_attempted",
        "freeThrowsPercentage": "free_throws_percentage",
        "reboundsOffensive": "rebounds_offensive",
        "reboundsTotal": "rebounds_total",
        "assists": "assists",
        "turnovers": "turnovers",
    }
    stats = []
    with (
        zipfile.ZipFile(root / "data/csv.zip") as archive,
        archive.open(
            "csv/kaggle_eoinamoore_historical_nba/TeamStatistics.csv"
        ) as stream,
    ):
        for r in csv.DictReader(io.TextIOWrapper(stream)):
            gid = r["gameId"].zfill(10)
            if gid in ids and r["teamId"] in participants[gid]:
                item = {
                    new: (
                        gid
                        if old == "gameId"
                        else r[old]
                        if old == "teamId"
                        else float(r[old] or "nan")
                    )
                    for old, new in rename.items()
                }
                stats.append(item)
    teams = pd.DataFrame(stats)
    if teams.duplicated(["game_id", "team_id"]).any():
        raise ValueError("Duplicate historical team box scores.")
    observations = pd.DataFrame(
        [
            {
                "game_id": g["id"],
                "game_datetime_source": str(g["day"]),
                "season_start": g["season"],
                "home_team_id": g["home"],
                "away_team_id": g["away"],
                "home_win": g["y"],
                "split": "unused",
            }
            for g in games
        ]
    )
    original = build_features(observations, teams).set_index("game_id")
    availability = json.loads(
        (root / "data/processed/experiments/availability_midnight_v1.json").read_text()
    )
    power = margin_features(games)
    core = build_rows(games, alpha=0.08)
    extras = pd.DataFrame(
        [
            dict(
                game_id=r["game"]["id"],
                **dict(
                    zip(
                        ["history_" + x for x in FEATURE_NAMES]
                        + RATING_NAMES
                        + AVAILABILITY_NAMES,
                        r["x"]
                        + power[r["game"]["id"]]
                        + availability["features"][r["game"]["id"]],
                    )
                ),
            )
            for r in core
        ]
    ).set_index("game_id")
    frame = (
        original.drop(columns=["split"])
        .join(extras, validate="one_to_one")
        .reset_index()
    )
    if len(frame) != 8283 or len(teams) != 16566:
        raise ValueError(
            f"Unexpected historical coverage: {len(frame)} games, {len(teams)} box scores."
        )
    cache.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(cache, index=False)
    return frame


def score(y, p):
    return {
        "games": len(y),
        "accuracy": float(accuracy_score(y, p >= 0.5)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "brier": float(brier_score_loss(y, p)),
        "roc_auc": float(roc_auc_score(y, p)),
    }


def model_grid():
    models = {}
    for c in [0.01, 0.1, 1.0]:
        models[f"logistic_C{c}"] = make_pipeline(
            SimpleImputer(
                strategy="median", add_indicator=True, keep_empty_features=True
            ),
            StandardScaler(),
            LogisticRegression(C=c, max_iter=3000, random_state=42),
        )
    for depth in [3, 5]:
        for reg in [5, 20]:
            models[f"catboost_depth{depth}_l2{reg}"] = make_pipeline(
                SimpleImputer(
                    strategy="median", add_indicator=True, keep_empty_features=True
                ),
                CatBoostClassifier(
                    iterations=450,
                    depth=depth,
                    learning_rate=0.035,
                    l2_leaf_reg=reg,
                    loss_function="Logloss",
                    random_seed=42,
                    thread_count=2,
                    verbose=False,
                    allow_writing_files=False,
                ),
            )
    for leaves in [7, 15]:
        models[f"hgb_leaves{leaves}"] = make_pipeline(
            SimpleImputer(
                strategy="median", add_indicator=True, keep_empty_features=True
            ),
            HistGradientBoostingClassifier(
                max_iter=250,
                max_leaf_nodes=leaves,
                learning_rate=0.035,
                min_samples_leaf=40,
                l2_regularization=10,
                early_stopping=False,
                random_state=42,
            ),
        )
    models["extra_trees"] = make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
        ExtraTreesClassifier(
            n_estimators=400,
            max_depth=7,
            min_samples_leaf=15,
            random_state=42,
            n_jobs=2,
        ),
    )
    return models


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    frame = build_frame(args.root, args.cache)
    core = ["history_" + x for x in FEATURE_NAMES] + RATING_NAMES
    groups = {
        "score_injury": core + AVAILABILITY_NAMES,
        "box_injury": FEATURES + AVAILABILITY_NAMES,
        "combined": FEATURES + core + AVAILABILITY_NAMES,
    }
    args.output.mkdir(parents=True)
    models, results, predictions = model_grid(), [], {}
    validation = frame[frame.season_start.isin([2023, 2024])]
    for group, columns in groups.items():
        for name, template in models.items():
            scores, probabilities = [], []
            for season in [2023, 2024]:
                train, valid = (
                    frame[frame.season_start < season],
                    frame[frame.season_start == season],
                )
                model = clone(template)
                model.fit(train[columns], train.home_win.astype(int))
                p = model.predict_proba(valid[columns])[:, 1]
                scores.append(score(valid.home_win, p))
                probabilities.extend(p.tolist())
            key = group + "/" + name
            predictions[key] = np.asarray(probabilities)
            result = {
                "name": key,
                "group": group,
                "model": name,
                "folds": scores,
                "validation_log_loss": float(np.mean([s["log_loss"] for s in scores])),
            }
            results.append(result)
            (args.output / "validation_progress.json").write_text(
                json.dumps(results, indent=2) + "\n"
            )
            print(json.dumps(result), flush=True)
    # Test small probability blends of validation-selected members only.
    leaders = sorted(results, key=lambda x: x["validation_log_loss"])[:4]
    blend_specs = {}
    for i, first in enumerate(leaders):
        for second in leaders[i + 1 :]:
            for weight in [0.25, 0.5, 0.75]:
                p = (
                    weight * predictions[first["name"]]
                    + (1 - weight) * predictions[second["name"]]
                )
                n = (validation.season_start == 2023).sum()
                scores = [
                    score(validation.home_win.iloc[:n], p[:n]),
                    score(validation.home_win.iloc[n:], p[n:]),
                ]
                name = f"blend_{len(blend_specs)}"
                blend_specs[name] = {
                    "first": first["name"],
                    "second": second["name"],
                    "weight": weight,
                }
                results.append(
                    {
                        "name": name,
                        "model": "blend",
                        "folds": scores,
                        "validation_log_loss": float(
                            np.mean([s["log_loss"] for s in scores])
                        ),
                    }
                )
    winner = min(results, key=lambda x: x["validation_log_loss"])
    prior = json.loads(
        (args.root / "reports/result_prediction_experiment_v6/metrics.json").read_text()
    )
    better_validation = (
        winner["validation_log_loss"] < prior["selected"]["validation_log_loss"]
    )
    train, test = frame[frame.season_start <= 2024], frame[frame.season_start == 2025]
    fitted = {}

    def fit_member(name):
        group, technique = name.split("/")
        pipeline = clone(models[technique]).fit(
            train[groups[group]], train.home_win.astype(int)
        )
        fitted[name] = {"model": pipeline, "features": groups[group]}
        return pipeline.predict_proba(test[groups[group]])[:, 1]

    if winner["model"] == "blend":
        spec = blend_specs[winner["name"]]
        p = spec["weight"] * fit_member(spec["first"]) + (
            1 - spec["weight"]
        ) * fit_member(spec["second"])
    else:
        p = fit_member(winner["name"])
    # Historical labels are aligned before evaluating the chosen candidate.
    previous = pd.read_csv(
        args.root / "reports/result_prediction_experiment_v6/test_predictions.csv",
        dtype={"game_id": str},
    ).set_index("game_id")
    old = pd.read_csv(
        args.root / "reports/result_prediction/test_predictions.csv",
        dtype={"game_id": str},
    ).set_index("game_id")
    if set(test.game_id) != set(old.index) or not np.array_equal(
        old.loc[test.game_id, "home_win"].to_numpy(), test.home_win.to_numpy()
    ):
        raise ValueError("Historical test identity mismatch.")
    original = old.loc[test.game_id, "probability_logistic_C0.1"].to_numpy()
    prior_p = previous.loc[test.game_id, "candidate_probability"].to_numpy()
    report = {
        "selected": winner,
        "better_than_prior_on_validation": better_validation,
        "prior_validation_log_loss": prior["selected"]["validation_log_loss"],
        "test": {
            "candidate": score(test.home_win, p),
            "prior_injury_candidate": score(test.home_win, prior_p),
            "original": score(test.home_win, original),
        },
        "candidates": results,
        "blend_specs": blend_specs,
        "groups": groups,
        "packages": {
            name: version(name)
            for name in ["numpy", "pandas", "scikit-learn", "catboost", "joblib"]
        },
        "base_branch": "feature/ml-reports-api",
        "base_commit": "86219a8b76a207d662f504e440bdbc5d751d41d9",
        "branch": "feature/finetune-prediction",
        "production_model_replaced": False,
        "caveat": "Historical test already inspected. Selection uses earlier chronological validation seasons only.",
    }
    joblib.dump(
        {
            "fitted": fitted,
            "selected": winner,
            "blend_specs": blend_specs,
            "trained_through": str(train.game_date.max()),
        },
        args.output / "model.joblib",
    )
    report["model_sha256"] = hashlib.sha256(
        (args.output / "model.joblib").read_bytes()
    ).hexdigest()
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    rows = [
        {"game": {"y": int(r.home_win), "day": r.game_date}} for r in test.itertuples()
    ]
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(rows, p, original), indent=2) + "\n"
    )
    out = test[
        ["game_id", "game_date", "home_team_id", "away_team_id", "home_win"]
    ].copy()
    out["candidate_probability"] = p
    out.to_csv(args.output / "test_predictions.csv", index=False)
    (args.output / "_SUCCESS").write_text(
        "Library models selected on chronological validation and historical test identities checked.\n"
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
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        run(args)
