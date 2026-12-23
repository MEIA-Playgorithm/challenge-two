"""Evaluate a frozen validation-selected specification on the next season once."""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

import joblib
import numpy as np
import pandas as pd
from experiment_availability import AVAILABILITY_NAMES, build_cached
from experiment_margin_ratings import RATING_NAMES, margin_features
from experiment_results import FEATURE_NAMES, build_rows, load_games, paired_uncertainty
from finetune_availability_deltas import DELTA_NAMES, build_deltas
from finetune_prediction import score
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits


def build_forward_frame(root, cache, source_cache):
    if cache.exists():
        return pd.read_csv(
            cache, dtype={"game_id": str, "home_team_id": str, "away_team_id": str}
        )
    games = load_games(
        root / "data/csv/kaggle_eoinamoore_historical_nba/Games.csv", last_season=2026
    )
    source = build_cached(
        SimpleNamespace(cache=source_cache, archive=root / "data/csv.zip"), games
    )
    core, ratings = build_rows(games, alpha=0.08), margin_features(games)
    deltas = build_deltas(games, source["team_features"])
    names = (
        ["history_" + x for x in FEATURE_NAMES]
        + RATING_NAMES
        + AVAILABILITY_NAMES
        + DELTA_NAMES
    )
    frame = pd.DataFrame(
        [
            dict(
                game_id=r["game"]["id"],
                game_date=str(r["game"]["day"]),
                season_start=r["game"]["season"],
                home_team_id=r["game"]["home"],
                away_team_id=r["game"]["away"],
                home_win=r["game"]["y"],
                elo=r["elo"],
                **dict(
                    zip(
                        names,
                        r["x"]
                        + ratings[r["game"]["id"]]
                        + source["features"][r["game"]["id"]]
                        + deltas[r["game"]["id"]],
                    )
                ),
            )
            for r in core
        ]
    )
    cache.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(cache, index=False)
    return frame


def fit(spec, features, train):
    pipeline = make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        LogisticRegression(C=spec["c"], max_iter=3000, random_state=42),
    )
    weights = None
    if spec["decay"]:
        elapsed = (
            pd.to_datetime(train.game_date).max() - pd.to_datetime(train.game_date)
        ).dt.days
        weights = np.power(2, -elapsed.to_numpy() / spec["decay"])
        weights *= len(weights) / weights.sum()
    return pipeline.fit(
        train[features],
        train.home_win.astype(int),
        logisticregression__sample_weight=weights,
    )


def run(args):
    if args.output.exists():
        raise ValueError(
            "This forward evaluation has already run. Preserve its output."
        )
    selected = json.loads((args.selected / "metrics.json").read_text())
    # Freeze all choices before reading any next-season observations.
    spec = selected["selected"]["spec"]
    features = selected["groups"][spec["group"]]
    threshold = selected["validated_threshold"]
    frame = build_forward_frame(args.root, args.cache, args.source_cache)
    train, test = frame[frame.season_start <= 2025], frame[frame.season_start == 2026]
    if test.empty:
        raise ValueError("No completed forward-season games.")
    pipeline = fit(spec, features, train)
    p = pipeline.predict_proba(test[features])[:, 1]
    core = ["history_" + x for x in FEATURE_NAMES] + RATING_NAMES
    reference = fit(spec, core, train)
    baseline = reference.predict_proba(test[core])[:, 1]
    elo = test.elo.to_numpy()
    report = {
        "selection": "Frozen specification and threshold from the two earlier validation seasons.",
        "specification": spec,
        "features": features,
        "threshold": threshold,
        "trained_seasons": "2019-20 through 2025-26",
        "test_season": "2026-27",
        "first_date": str(test.game_date.min()),
        "last_date": str(test.game_date.max()),
        "metrics": {
            "candidate": score(test.home_win, p),
            "score_history_reference": score(test.home_win, baseline),
            "elo": score(test.home_win, elo),
        },
        "candidate_accuracy_at_validated_threshold": float(
            np.mean((p >= threshold) == test.home_win.to_numpy())
        ),
        "baseline_home_win_rate": float(test.home_win.mean()),
        "caveat": "Only an early-season sample. This is rolling daily evaluation with earlier observed games, not a season-opening forecast.",
        "production_model_replaced": False,
    }
    args.output.mkdir(parents=True)
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    rows = [
        {"game": {"y": int(r.home_win), "day": r.game_date}} for r in test.itertuples()
    ]
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(rows, p, baseline), indent=2) + "\n"
    )
    joblib.dump(
        {
            "model": pipeline,
            "features": features,
            "threshold": threshold,
            "trained_through": str(train.game_date.max()),
        },
        args.output / "model.joblib",
    )
    test[["game_id", "game_date", "home_team_id", "away_team_id", "home_win"]].assign(
        candidate_probability=p, score_history_probability=baseline, elo_probability=elo
    ).to_csv(args.output / "predictions.csv", index=False)
    (args.output / "_SUCCESS").write_text(
        "Frozen configuration evaluated on the next season.\n"
    )
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--selected", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--source-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    with threadpool_limits(limits=2):
        run(parser.parse_args())
