"""Test approximate city-to-city travel and venue context as pregame features."""

import argparse
import csv
import itertools
import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import joblib
import numpy as np
import pandas as pd
from experiment_results import load_games, paired_uncertainty
from finetune_prediction import score
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

# Rounded city centers are experimental proxies, not observed flight itineraries.
LOCATIONS = {
    "1610612737": (33.75, -84.39, "America/New_York"),
    "1610612738": (42.36, -71.06, "America/New_York"),
    "1610612739": (41.50, -81.69, "America/New_York"),
    "1610612740": (29.95, -90.07, "America/Chicago"),
    "1610612741": (41.88, -87.63, "America/Chicago"),
    "1610612742": (32.78, -96.80, "America/Chicago"),
    "1610612743": (39.74, -104.99, "America/Denver"),
    "1610612744": (37.77, -122.42, "America/Los_Angeles"),
    "1610612745": (29.76, -95.37, "America/Chicago"),
    "1610612746": (34.05, -118.24, "America/Los_Angeles"),
    "1610612747": (34.05, -118.24, "America/Los_Angeles"),
    "1610612748": (25.76, -80.19, "America/New_York"),
    "1610612749": (43.04, -87.91, "America/Chicago"),
    "1610612750": (44.98, -93.27, "America/Chicago"),
    "1610612751": (40.68, -73.94, "America/New_York"),
    "1610612752": (40.71, -74.01, "America/New_York"),
    "1610612753": (28.54, -81.38, "America/New_York"),
    "1610612754": (39.77, -86.16, "America/Indiana/Indianapolis"),
    "1610612755": (39.95, -75.16, "America/New_York"),
    "1610612756": (33.45, -112.07, "America/Phoenix"),
    "1610612757": (45.52, -122.68, "America/Los_Angeles"),
    "1610612758": (38.58, -121.49, "America/Los_Angeles"),
    "1610612759": (29.42, -98.49, "America/Chicago"),
    "1610612760": (35.47, -97.52, "America/Chicago"),
    "1610612761": (43.65, -79.38, "America/Toronto"),
    "1610612762": (40.76, -111.89, "America/Denver"),
    "1610612763": (35.15, -90.05, "America/Chicago"),
    "1610612764": (38.91, -77.04, "America/New_York"),
    "1610612765": (42.33, -83.05, "America/New_York"),
    "1610612766": (35.23, -80.84, "America/New_York"),
}
NAMES = [
    "home_travel_km",
    "away_travel_km",
    "diff_travel_km",
    "home_eastward_hours",
    "away_eastward_hours",
    "diff_eastward_hours",
    "home_travel_per_rest_day",
    "away_travel_per_rest_day",
    "home_previous_road_streak",
    "away_previous_road_streak",
    "neutral_venue",
    "denver_or_utah_venue",
]


def distance(a, b):
    lat1, lat2 = math.radians(a[0]), math.radians(b[0])
    dl, dn = lat2 - lat1, math.radians(b[1] - a[1])
    h = math.sin(dl / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dn / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(min(1, h)))


def travel_features(games, labels):
    last, streaks, output = {}, {}, {}
    for day, daily in itertools.groupby(games, key=lambda g: g["day"]):
        daily = list(daily)
        pending = []
        for g in daily:
            label = labels.get(g["id"], "")
            venue, neutral = LOCATIONS[g["home"]], False
            if g["season"] == 2019 and str(day) >= "2020-07-30":
                venue, neutral = LOCATIONS["1610612753"], True
            for name, location in [
                ("Paris", (48.86, 2.35, "Europe/Paris")),
                ("Mexico", (19.43, -99.13, "America/Mexico_City")),
                ("London", (51.51, -0.13, "Europe/London")),
            ]:
                if name in label:
                    venue, neutral = location, True
            values = []
            for side in ["home", "away"]:
                previous = last.get(g[side])
                km, shift, gap = 0.0, 0.0, 14
                if previous:
                    gap = (day - previous[0]).days
                    if gap <= 7:
                        km = distance(previous[1], venue)
                        old_offset = (
                            datetime.combine(previous[0], datetime.min.time())
                            .replace(tzinfo=ZoneInfo(previous[1][2]))
                            .utcoffset()
                            .total_seconds()
                            / 3600
                        )
                        new_offset = (
                            datetime.combine(day, datetime.min.time())
                            .replace(tzinfo=ZoneInfo(venue[2]))
                            .utcoffset()
                            .total_seconds()
                            / 3600
                        )
                        shift = new_offset - old_offset
                values.append(
                    [
                        km,
                        shift,
                        km / max(1, gap),
                        streaks.get(g[side], 0) if gap <= 7 else 0,
                    ]
                )
                pending.append((g[side], venue, side == "home"))
            h, a = values
            output[g["id"]] = [
                h[0],
                a[0],
                h[0] - a[0],
                h[1],
                a[1],
                h[1] - a[1],
                h[2],
                a[2],
                h[3],
                a[3],
                float(neutral),
                float(g["home"] in ["1610612743", "1610612762"] and not neutral),
            ]
        for team, venue, home in pending:
            last[team] = day, venue
            streaks[team] = 0 if home else streaks.get(team, 0) + 1
    return output


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    games = load_games(
        args.root / "data/csv/kaggle_eoinamoore_historical_nba/Games.csv"
    )
    with (
        args.root / "data/csv/kaggle_eoinamoore_historical_nba/Games.csv"
    ).open() as stream:
        labels = {r["gameId"].zfill(10): r["gameLabel"] for r in csv.DictReader(stream)}
    additions = travel_features(games, labels)
    frame = pd.read_csv(
        args.cache, dtype={"game_id": str, "home_team_id": str, "away_team_id": str}
    )
    frame = frame[frame.season_start <= 2025].copy()
    for i, name in enumerate(NAMES):
        frame[name] = [additions[gid][i] for gid in frame.game_id]
    prior = json.loads((args.selected / "metrics.json").read_text())
    base = prior["groups"][prior["selected"]["spec"]["group"]]
    groups = {
        "travel": base + NAMES,
        "distance": base + NAMES[:3] + NAMES[6:8],
        "timezone": base + NAMES[3:6] + NAMES[10:],
    }
    specs = [
        {"group": group, "c": c, "decay": decay}
        for group, c, decay in itertools.product(
            groups, [0.005, 0.02, 0.1, 1.0], [None, 730]
        )
    ]
    args.output.mkdir(parents=True)

    def fitted(spec, train):
        pipeline = make_pipeline(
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
        return pipeline.fit(
            train[groups[spec["group"]]],
            train.home_win.astype(int),
            logisticregression__sample_weight=weight,
        )

    results = []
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
        results.append(result)
        print(json.dumps(result), flush=True)
    selected = min(results, key=lambda x: x["validation_log_loss"])
    train, test = frame[frame.season_start <= 2024], frame[frame.season_start == 2025]
    model = fitted(selected["spec"], train)
    p = model.predict_proba(test[groups[selected["spec"]["group"]]])[:, 1]
    old = pd.read_csv(
        args.root / "reports/result_prediction/test_predictions.csv",
        dtype={"game_id": str},
    ).set_index("game_id")
    if set(test.game_id) != set(old.index) or not np.array_equal(
        test.home_win.to_numpy(), old.loc[test.game_id, "home_win"].to_numpy()
    ):
        raise ValueError("Historical test identity mismatch.")
    original = old.loc[test.game_id, "probability_logistic_C0.1"].to_numpy()
    report = {
        "selected": selected,
        "candidates": results,
        "groups": groups,
        "test": {
            "candidate": score(test.home_win, p),
            "original": score(test.home_win, original),
        },
        "better_than_prior_on_validation": selected["validation_log_loss"]
        < prior["selected"]["validation_log_loss"],
        "assumption": "Rounded city centers and nominal home venues, not observed itineraries; overseas and bubble games have explicit approximations.",
        "production_model_replaced": False,
    }
    (args.output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    joblib.dump(
        {"model": model, "features": groups[selected["spec"]["group"]]},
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
        "Approximate travel-context experiment complete.\n"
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
    parser.add_argument("--output", type=Path, required=True)
    with threadpool_limits(limits=2):
        run(parser.parse_args())
