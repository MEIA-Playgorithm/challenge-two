"""Run chronological score-history experiments using the Python standard library.

This experiment does not replace the production model. Select candidates on
2023-24 and 2024-25 only, then evaluate the selected candidate on 2025-26.
"""

import argparse
import csv
import hashlib
import itertools
import json
import math
import random
from collections import defaultdict
from datetime import date
from pathlib import Path

FEATURE_NAMES = [
    "elo_logit",
    "diff_last5_margin",
    "diff_last10_margin",
    "diff_last20_margin",
    "diff_season_margin",
    "diff_ewma_margin",
    "diff_last10_opponent_adjusted_margin",
    "diff_last10_win_rate",
    "diff_rest_days",
    "diff_back_to_back",
    "diff_games_previous3days",
    "diff_games_previous7days",
    "diff_last10_margin_std",
    "diff_shrunk_previous_season_margin",
]


def sigmoid(value):
    value = max(-35.0, min(35.0, value))
    return 1.0 / (1.0 + math.exp(-value))


def load_games(path, last_season=2025):
    games, seen = [], set()
    with Path(path).open() as stream:
        for row in csv.DictReader(stream):
            gid = row["gameId"].zfill(10)
            if not gid.startswith("002"):
                continue
            season = 2000 + int(gid[3:5])
            if not 2019 <= season <= last_season:
                continue
            try:
                home_score, away_score = (
                    float(row["homeScore"]),
                    float(row["awayScore"]),
                )
            except ValueError:
                continue
            if min(home_score, away_score) <= 0 or home_score == away_score:
                continue
            if gid in seen:
                raise ValueError(f"Duplicate game ID: {gid}")
            seen.add(gid)
            games.append(
                {
                    "id": gid,
                    "day": date.fromisoformat(row["gameDateTimeEst"][:10]),
                    "season": season,
                    "home": row["hometeamId"],
                    "away": row["awayteamId"],
                    "home_name": row["hometeamCity"] + " " + row["hometeamName"],
                    "away_name": row["awayteamCity"] + " " + row["awayteamName"],
                    "margin": home_score - away_score,
                    "y": int(home_score > away_score),
                }
            )
    return sorted(games, key=lambda g: (g["day"], g["id"]))


def mean(values):
    return sum(values) / len(values) if values else 0.0


def build_rows(games, k=20, advantage=65, retention=0.75, mov=False, alpha=0.15):
    """Freeze every team's history for a complete calendar day."""
    elo, history, prior, form = {}, defaultdict(list), {}, {}
    rows = []
    previous_season = None
    for day, daily in itertools.groupby(games, key=lambda g: g["day"]):
        daily = list(daily)
        season = daily[0]["season"]
        if previous_season is not None and season != previous_season:
            elo = {t: 1500 + retention * (v - 1500) for t, v in elo.items()}
            prior = {t: mean([x[1] for x in h]) for t, h in history.items()}
            history, form = defaultdict(list), {}
        previous_season = season
        pending = []
        for g in daily:
            home, away = g["home"], g["away"]
            difference = elo.get(home, 1500) - elo.get(away, 1500)
            logit = (difference + advantage) * math.log(10) / 400
            probability = sigmoid(logit)
            summaries = []
            for team in (home, away):
                h = history[team]
                rest = min((day - h[-1][0]).days, 14) if h else 7
                # Previous-season estimates shrink toward zero as current history grows.
                shrink = 10 / (10 + len(h))
                summaries.append(
                    [
                        mean([x[1] for x in h[-5:]]),
                        mean([x[1] for x in h[-10:]]),
                        mean([x[1] for x in h[-20:]]),
                        mean([x[1] for x in h]),
                        form.get(team, prior.get(team, 0.0)),
                        mean([x[2] for x in h[-10:]]),
                        mean([x[3] for x in h[-10:]]),
                        rest,
                        float(rest == 1),
                        sum(0 < (day - x[0]).days <= 3 for x in h),
                        sum(0 < (day - x[0]).days <= 7 for x in h),
                        math.sqrt(
                            mean(
                                [
                                    (x[1] - mean([r[1] for r in h[-10:]])) ** 2
                                    for x in h[-10:]
                                ]
                            )
                        ),
                        prior.get(team, 0.0) * shrink,
                    ]
                )
            features = [logit] + [h - a for h, a in zip(*summaries)]
            rows.append({"game": g, "x": features, "elo": probability})
            pending.append((g, probability, difference))
        changes = defaultdict(float)
        for g, probability, difference in pending:
            margin = g["margin"]
            signed_difference = difference if g["y"] else -difference
            multiplier = (
                math.log1p(abs(margin)) * 2.2 / (2.2 + 0.001 * signed_difference)
                if mov
                else 1.0
            )
            delta = k * multiplier * (g["y"] - probability)
            changes[g["home"]] += delta
            changes[g["away"]] -= delta
            for team, sign, opponent in [
                (g["home"], 1, g["away"]),
                (g["away"], -1, g["home"]),
            ]:
                opponent_rating = (elo.get(opponent, 1500) - 1500) / 28
                adjusted = sign * margin + opponent_rating
                history[team].append(
                    (day, sign * margin, adjusted, float(sign * margin > 0))
                )
                old = form.get(team, prior.get(team, 0.0))
                form[team] = alpha * sign * margin + (1 - alpha) * old
        for team, change in changes.items():
            elo[team] = elo.get(team, 1500) + change
    return rows


def fit_logistic(rows, indices, penalty, iterations=160):
    """Fit standardized logistic regression with deterministic batch gradients."""
    n = len(rows)
    centers = [mean([r["x"][i] for r in rows]) for i in indices]
    scales = [
        max(1e-8, math.sqrt(mean([(r["x"][i] - m) ** 2 for r in rows])))
        for i, m in zip(indices, centers)
    ]
    matrix = [
        [1.0] + [(r["x"][i] - m) / s for i, m, s in zip(indices, centers, scales)]
        for r in rows
    ]
    weights = [0.0] * len(matrix[0])
    for _ in range(iterations):
        gradient = [0.0] * len(weights)
        for r, x in zip(rows, matrix):
            error = sigmoid(sum(w * v for w, v in zip(weights, x))) - r["game"]["y"]
            for j, value in enumerate(x):
                gradient[j] += error * value
        weights = [
            w - 0.15 * (g / n + (penalty * w if j else 0))
            for j, (w, g) in enumerate(zip(weights, gradient))
        ]
    return {
        "indices": indices,
        "centers": centers,
        "scales": scales,
        "weights": weights,
    }


def predict(model, rows):
    result = []
    for row in rows:
        x = [1.0] + [
            (row["x"][i] - m) / s
            for i, m, s in zip(model["indices"], model["centers"], model["scales"])
        ]
        result.append(sigmoid(sum(w * v for w, v in zip(model["weights"], x))))
    return result


def metrics(rows, probabilities):
    y = [r["game"]["y"] for r in rows]
    n = len(y)
    return {
        "games": n,
        "accuracy": mean(
            [float((p >= 0.5) == target) for target, p in zip(y, probabilities)]
        ),
        "log_loss": mean(
            [
                -target * math.log(max(p, 1e-15))
                - (1 - target) * math.log(max(1 - p, 1e-15))
                for target, p in zip(y, probabilities)
            ]
        ),
        "brier": mean([(p - target) ** 2 for target, p in zip(y, probabilities)]),
    }


def audit_saved(path):
    totals = defaultdict(lambda: {"games": 0, "expected_wins": 0.0, "actual_wins": 0})
    with Path(path).open() as stream:
        for r in csv.DictReader(stream):
            p, y = float(r["probability_logistic_C0.1"]), int(r["home_win"])
            for team, probability, win in [
                (r["home_team_id"], p, y),
                (r["away_team_id"], 1 - p, 1 - y),
            ]:
                totals[team]["games"] += 1
                totals[team]["expected_wins"] += probability
                totals[team]["actual_wins"] += win
    return totals


def paired_uncertainty(rows, candidate, baseline, replicates=2000):
    """Resample complete days, preserving paired model comparisons."""
    days = defaultdict(list)
    for r, p, q in zip(rows, candidate, baseline):
        y = r["game"]["y"]
        delta_accuracy = int((p >= 0.5) == bool(y)) - int((q >= 0.5) == bool(y))
        delta_loss = (
            -y * math.log(p)
            - (1 - y) * math.log(1 - p)
            + y * math.log(q)
            + (1 - y) * math.log(1 - q)
        )
        days[r["game"]["day"]].append((delta_accuracy, delta_loss))
    blocks, samples, rng = list(days.values()), [], random.Random(42)
    for _ in range(replicates):
        sample = [value for _ in blocks for value in rng.choice(blocks)]
        samples.append((mean([x[0] for x in sample]), mean([x[1] for x in sample])))
    intervals = {}
    for i, key in enumerate(["accuracy_difference", "log_loss_difference"]):
        values = sorted(x[i] for x in samples)
        intervals[key] = [
            values[int(0.025 * replicates)],
            values[int(0.975 * replicates) - 1],
        ]
    return {
        "replicates": replicates,
        "seed": 42,
        "intervals": intervals,
        "scope": "Conditional on the existing fitted models and this retrospective season; not training uncertainty.",
    }


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    games = load_games(args.input)
    cached = {}
    candidates = []
    for k, advantage, retention, mov in itertools.product(
        [10, 20, 40], [35, 65], [0.5, 0.75], [False, True]
    ):
        name = f"elo_k{k}_home{advantage}_retain{retention}_mov{int(mov)}"
        candidates.append(
            {
                "name": name,
                "k": k,
                "advantage": advantage,
                "retention": retention,
                "mov": mov,
                "kind": "elo",
            }
        )
    for group, penalty, alpha in itertools.product(
        ["elo", "form", "schedule", "all"], [0.001, 0.02], [0.08, 0.25]
    ):
        candidates.append(
            {
                "name": f"logistic_{group}_l2{penalty}_alpha{alpha}",
                "kind": "logistic",
                "k": 20,
                "advantage": 65,
                "retention": 0.75,
                "mov": False,
                "group": group,
                "penalty": penalty,
                "alpha": alpha,
            }
        )
    groups = {
        "elo": [0],
        "form": list(range(7)) + [13],
        "schedule": [0, 8, 9, 10, 11],
        "all": list(range(14)),
    }
    results = []
    for candidate in candidates:
        key = (
            candidate["k"],
            candidate["advantage"],
            candidate["retention"],
            candidate["mov"],
            candidate.get("alpha", 0.15),
        )
        if key not in cached:
            cached[key] = build_rows(games, *key)
        rows = cached[key]
        scores = []
        for season in [2023, 2024]:
            train = [r for r in rows if r["game"]["season"] < season]
            valid = [r for r in rows if r["game"]["season"] == season]
            if candidate["kind"] == "elo":
                probabilities = [r["elo"] for r in valid]
            else:
                model = fit_logistic(
                    train, groups[candidate["group"]], candidate["penalty"]
                )
                probabilities = predict(model, valid)
            scores.append(metrics(valid, probabilities))
        results.append(
            {
                "candidate": candidate,
                "folds": scores,
                "mean_validation_log_loss": mean([s["log_loss"] for s in scores]),
            }
        )
        print(
            candidate["name"],
            round(results[-1]["mean_validation_log_loss"], 6),
            flush=True,
        )
    winner = min(results, key=lambda r: r["mean_validation_log_loss"])
    c = winner["candidate"]
    rows = cached[
        (c["k"], c["advantage"], c["retention"], c["mov"], c.get("alpha", 0.15))
    ]
    train = [r for r in rows if r["game"]["season"] <= 2024]
    test = [r for r in rows if r["game"]["season"] == 2025]
    model = (
        fit_logistic(train, groups[c["group"]], c["penalty"])
        if c["kind"] == "logistic"
        else None
    )
    p = predict(model, test) if model else [r["elo"] for r in test]
    # Read historical test probabilities only after candidate selection has finished.
    with args.baseline.open() as stream:
        old = {r["game_id"]: r for r in csv.DictReader(stream)}
    if set(old) != {r["game"]["id"] for r in test}:
        raise ValueError("Historical test game IDs do not match.")
    if any(int(old[r["game"]["id"]]["home_win"]) != r["game"]["y"] for r in test):
        raise ValueError("Historical test labels do not match.")
    baseline = [float(old[r["game"]["id"]]["probability_logistic_C0.1"]) for r in test]
    fixed_elo = [float(old[r["game"]["id"]]["probability_elo"]) for r in test]
    args.output.mkdir(parents=True)
    summary = {
        "selection": "Mean log loss over expanding-season validation on 2023-24 and 2024-25",
        "winner": winner,
        "test": {
            "candidate": metrics(test, p),
            "historical_logistic": metrics(test, baseline),
            "historical_elo": metrics(test, fixed_elo),
        },
        "production_model_replaced": False,
        "fitted_logistic": model,
        "feature_names": FEATURE_NAMES,
        "optimizer": {"iterations": 160, "learning_rate": 0.15},
        "caveat": "2025-26 was previously inspected in this project; this is a retrospective comparison, not a new untouched test.",
        "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "candidates": results,
    }
    (args.output / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(test, p, baseline), indent=2) + "\n"
    )
    names = {g[side]: g[side + "_name"] for g in games for side in ["home", "away"]}
    audit = audit_saved(args.baseline)
    predicted = defaultdict(float)
    for r, probability in zip(test, p):
        predicted[r["game"]["home"]] += probability
        predicted[r["game"]["away"]] += 1 - probability
    with (args.output / "team_wins.csv").open("w") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "team_id",
                "team",
                "games",
                "actual_wins",
                "historical_expected_wins",
                "candidate_expected_wins",
            ],
        )
        writer.writeheader()
        for team, a in sorted(audit.items()):
            writer.writerow(
                {
                    "team_id": team,
                    "team": names.get(team, team),
                    "games": a["games"],
                    "actual_wins": a["actual_wins"],
                    "historical_expected_wins": a["expected_wins"],
                    "candidate_expected_wins": predicted[team],
                }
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
    (args.output / "_SUCCESS").write_text(
        "Chronological experiment and historical test alignment checked.\n"
    )
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k in ["winner", "test"]}, indent=2
        ),
        flush=True,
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
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
