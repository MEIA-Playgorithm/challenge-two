"""Query a trusted fitted artifact against its precomputed pregame feature table."""

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd


def prediction(bundle, frame, game_id):
    features = bundle["features"]
    if "home_win" in features:
        raise ValueError("The outcome cannot be a predictor.")
    if frame.game_id.duplicated().any():
        raise ValueError("Feature game IDs must be unique.")
    rows = frame[frame.game_id.eq(game_id)]
    if len(rows) != 1:
        raise ValueError("Choose a game present in the feature table.")
    day = pd.Timestamp(rows.game_date.iloc[0]).normalize()
    cutoff = pd.Timestamp(bundle["trained_through"]).normalize()
    if day <= cutoff:
        raise ValueError(
            "The prediction date must follow the fitted model training cutoff."
        )
    probability = float(bundle["model"].predict_proba(rows[features])[0, 1])
    threshold = float(bundle.get("threshold", 0.5))
    return {
        "game_id": game_id,
        "game_date": str(day.date()),
        "home_team_id": str(rows.home_team_id.iloc[0]),
        "away_team_id": str(rows.away_team_id.iloc[0]),
        "home_win_probability": probability,
        "away_win_probability": 1 - probability,
        "decision_threshold": threshold,
        "predicted_home_win": probability >= threshold,
        "trained_through": str(cutoff.date()),
        "feature_cutoff": "Game histories from earlier days; injury report versions before game-day 00:00 US Eastern.",
        "scope": "One daily pregame forecast, not an entire season forecast frozen at opening day.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model",
        type=Path,
        required=True,
        help="Trusted locally trained joblib artifact.",
    )
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--game-id", required=True)
    args = parser.parse_args()
    frame = pd.read_csv(
        args.features, dtype={"game_id": str, "home_team_id": str, "away_team_id": str}
    )
    print(
        json.dumps(prediction(joblib.load(args.model), frame, args.game_id), indent=2)
    )
