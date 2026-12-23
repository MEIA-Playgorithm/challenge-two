"""Evaluate online opponent-adjusted margin ratings and a converged logistic fit."""

import argparse
import csv
import itertools
import json
import math
from collections import defaultdict
from pathlib import Path

from experiment_results import (
    FEATURE_NAMES,
    build_rows,
    load_games,
    mean,
    metrics,
    paired_uncertainty,
    predict,
)

RATING_SETTINGS = list(itertools.product([0.025, 0.05, 0.1], [0.5, 0.8]))
RATING_NAMES = [
    f"margin_rating_rate{rate}_retention{retention}"
    for rate, retention in RATING_SETTINGS
]


def margin_features(games):
    """Update power ratings from earlier days using prediction residuals."""
    ratings = [{} for _ in RATING_SETTINGS]
    result, previous_season = {}, None
    for day, daily in itertools.groupby(games, key=lambda g: g["day"]):
        daily = list(daily)
        season = daily[0]["season"]
        if previous_season is not None and season != previous_season:
            ratings = [
                {t: retention * v for t, v in rating.items()}
                for rating, (_, retention) in zip(ratings, RATING_SETTINGS)
            ]
        previous_season = season
        updates = [defaultdict(float) for _ in ratings]
        for g in daily:
            differences = []
            for j, (rating, (rate, _)) in enumerate(zip(ratings, RATING_SETTINGS)):
                diff = rating.get(g["home"], 0) - rating.get(g["away"], 0)
                differences.append(diff)
                # The clipped residual limits one blowout's influence on subsequent forecasts.
                residual = max(-30, min(30, g["margin"] - (diff + 2.5)))
                updates[j][g["home"]] += rate * residual
                updates[j][g["away"]] -= rate * residual
            result[g["id"]] = differences
        for rating, changes in zip(ratings, updates):
            for team, delta in changes.items():
                rating[team] = rating.get(team, 0) + delta
    return result


def fit_coordinate(rows, indices, penalty=0.005, half_life=None, sweeps=45):
    """Minimize weighted logistic loss with coordinate Newton steps and line search."""
    centers = [mean([r["x"][i] for r in rows]) for i in indices]
    scales = [
        max(1e-8, math.sqrt(mean([(r["x"][i] - m) ** 2 for r in rows])))
        for i, m in zip(indices, centers)
    ]
    columns = [[1.0] * len(rows)] + [
        [(r["x"][i] - m) / s for r in rows] for i, m, s in zip(indices, centers, scales)
    ]
    y = [r["game"]["y"] for r in rows]
    latest = max(r["game"]["day"] for r in rows)
    weights = [
        2 ** (-(latest - r["game"]["day"]).days / half_life) if half_life else 1.0
        for r in rows
    ]
    total = sum(weights)
    weights = [w / total for w in weights]
    coefficients, logits = [0.0] * len(columns), [0.0] * len(rows)

    def objective(values, beta):
        return sum(
            w * (max(z, 0) + math.log1p(math.exp(-abs(z))) - target * z)
            for w, z, target in zip(weights, values, y)
        ) + 0.5 * penalty * sum(b * b for b in beta[1:])

    current = objective(logits, coefficients)
    initial = current
    for sweep in range(sweeps):
        largest = 0.0
        for j, x in enumerate(columns):
            probabilities = [1 / (1 + math.exp(-max(-35, min(35, z)))) for z in logits]
            grad = sum(
                w * (p - target) * v
                for w, p, target, v in zip(weights, probabilities, y, x)
            )
            curvature = sum(
                w * p * (1 - p) * v * v for w, p, v in zip(weights, probabilities, x)
            )
            if j:
                grad += penalty * coefficients[j]
                curvature += penalty
            delta = -grad / max(curvature, 1e-10)
            accepted = False
            for _ in range(15):
                trial = coefficients.copy()
                trial[j] += delta
                proposed = [z + delta * v for z, v in zip(logits, x)]
                loss = objective(proposed, trial)
                if loss <= current + 1e-12:
                    coefficients, logits, current, accepted = (
                        trial,
                        proposed,
                        loss,
                        True,
                    )
                    largest = max(largest, abs(delta))
                    break
                delta *= 0.5
            if not accepted:
                continue
        if largest < 1e-5:
            break
    return {
        "indices": indices,
        "centers": centers,
        "scales": scales,
        "weights": coefficients,
        "optimizer": {
            "sweeps": sweep + 1,
            "initial_objective": initial,
            "final_objective": current,
            "largest_last_step": largest,
            "converged": largest < 1e-5,
        },
    }


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    games = load_games(args.input)
    rows = build_rows(games, alpha=0.08)
    additions = margin_features(games)
    for row in rows:
        row["x"] += additions[row["game"]["id"]]
    groups = {
        "power": list(range(14, 20)),
        "history_power": list(range(20)),
        "power_context": list(range(14, 20)) + [0, 5, 8, 9, 10, 11],
    }
    specs = [
        {"group": group, "penalty": penalty, "half_life": decay}
        for group, penalty, decay in itertools.product(
            groups, [0.005, 0.02], [None, 730]
        )
    ]
    candidates = []
    for i, spec in enumerate(specs):
        scores, optimizers = [], []
        for season in [2023, 2024]:
            train = [r for r in rows if r["game"]["season"] < season]
            valid = [r for r in rows if r["game"]["season"] == season]
            model = fit_coordinate(
                train, groups[spec["group"]], spec["penalty"], spec["half_life"]
            )
            scores.append(metrics(valid, predict(model, valid)))
            optimizers.append(model["optimizer"])
        candidate = {
            "id": i,
            "spec": spec,
            "folds": scores,
            "validation_log_loss": mean([x["log_loss"] for x in scores]),
            "optimizers": optimizers,
        }
        candidates.append(candidate)
        print(json.dumps(candidate), flush=True)
    winner = min(candidates, key=lambda x: x["validation_log_loss"])
    train = [r for r in rows if r["game"]["season"] <= 2024]
    test = [r for r in rows if r["game"]["season"] == 2025]
    model = fit_coordinate(
        train,
        groups[winner["spec"]["group"]],
        winner["spec"]["penalty"],
        winner["spec"]["half_life"],
    )
    probabilities = predict(model, test)
    baseline = {r["game_id"]: r for r in csv.DictReader(args.baseline.open())}
    previous = {
        r["game_id"]: r
        for r in csv.DictReader(args.prior.joinpath("test_predictions.csv").open())
    }
    if set(baseline) != {r["game"]["id"] for r in test} or any(
        int(baseline[r["game"]["id"]]["home_win"]) != r["game"]["y"] for r in test
    ):
        raise ValueError("Historical test identity mismatch.")
    original = [
        float(baseline[r["game"]["id"]]["probability_logistic_C0.1"]) for r in test
    ]
    p1 = [float(previous[r["game"]["id"]]["candidate_probability"]) for r in test]
    summary = {
        "selected": winner,
        "candidates": candidates,
        "feature_names": FEATURE_NAMES + RATING_NAMES,
        "fitted_model": model,
        "test": {
            "candidate": metrics(test, probabilities),
            "original": metrics(test, original),
            "previous_candidate": metrics(test, p1),
        },
        "production_model_replaced": False,
        "caveat": "Historical test already inspected. Selection uses only 2023-24 and 2024-25 validation log loss.",
    }
    args.output.mkdir(parents=True)
    (args.output / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(test, probabilities, original), indent=2) + "\n"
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
        for r, p in zip(test, probabilities):
            g = r["game"]
            writer.writerow([g["id"], g["day"], g["home"], g["away"], g["y"], p])
    (args.output / "_SUCCESS").write_text(
        "Chronological margin-rating experiment checked.\n"
    )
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
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("reports/result_prediction/test_predictions.csv"),
    )
    parser.add_argument(
        "--prior", type=Path, default=Path("reports/result_prediction_experiment_v2")
    )
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
