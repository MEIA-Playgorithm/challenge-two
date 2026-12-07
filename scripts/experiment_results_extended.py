"""Compare richer pregame features and nonlinear models using chronological folds."""

import argparse
import bisect
import csv
import hashlib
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
    sigmoid,
)

TEAM_CODES = dict(
    zip(
        [
            "1610612737",
            "1610612738",
            "1610612739",
            "1610612740",
            "1610612741",
            "1610612742",
            "1610612743",
            "1610612744",
            "1610612745",
            "1610612746",
            "1610612747",
            "1610612748",
            "1610612749",
            "1610612750",
            "1610612751",
            "1610612752",
            "1610612753",
            "1610612754",
            "1610612755",
            "1610612756",
            "1610612757",
            "1610612758",
            "1610612759",
            "1610612760",
            "1610612761",
            "1610612762",
            "1610612763",
            "1610612764",
            "1610612765",
            "1610612766",
        ],
        [
            "ATL",
            "BOS",
            "CLE",
            "NOP",
            "CHI",
            "DAL",
            "DEN",
            "GSW",
            "HOU",
            "LAC",
            "LAL",
            "MIA",
            "MIL",
            "MIN",
            "BKN",
            "NYK",
            "ORL",
            "IND",
            "PHI",
            "PHX",
            "POR",
            "SAC",
            "SAS",
            "OKC",
            "TOR",
            "UTA",
            "MEM",
            "WAS",
            "DET",
            "CHA",
        ],
    )
)
BOX_FIELDS = [
    "effective_fg_pct",
    "off_rating_est",
    "def_rating_est",
    "turnover_rate",
    "offensive_rebound_rate",
    "free_throw_rate",
    "three_point_attempt_rate",
    "pace_est",
]
CONTEXT_NAMES = [
    "diff_last10_points_for",
    "diff_last10_points_against",
    "venue_margin_difference",
    "home_rest_days",
    "away_rest_days",
    "diff_games_previous14days",
    "diff_margin_trend",
    "diff_smoothed_season_margin",
    "home_games_played",
    "away_games_played",
    "absolute_elo_difference",
    "diff_road_streak",
]
EXTRA_NAMES = (
    CONTEXT_NAMES
    + [
        f"diff_{window}_{field}"
        for window in ["last5", "last15"]
        for field in BOX_FIELDS
    ]
    + ["home_box_history_count", "away_box_history_count"]
)


def load_boxes(directory):
    result, hashes = {}, {}
    for path in sorted(Path(directory).glob("*-team-game-results.csv")):
        if int(path.name[:4]) not in [2022, 2023, 2024, 2025]:
            continue
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open() as stream:
            for r in csv.DictReader(stream):
                key = (r["game_date"][:10], r["team"], r["opponent"])
                if key in result:
                    raise ValueError(f"Duplicate box-score key: {key}")
                result[key] = r
    return result, hashes


def add_features(games, rows, boxes):
    """Use a box score only after its full game day has finished."""
    history, box_history = defaultdict(list), defaultdict(list)
    prior, previous_season, matched, source_issues = {}, None, 0, []
    for day, indices in itertools.groupby(
        range(len(games)), key=lambda i: games[i]["day"]
    ):
        indices = list(indices)
        season = games[indices[0]]["season"]
        if previous_season is not None and season != previous_season:
            prior = {t: mean([x["margin"] for x in h]) for t, h in history.items()}
            history, box_history = defaultdict(list), defaultdict(list)
        previous_season = season
        pending = []
        for i in indices:
            g = games[i]
            summaries, venue = [], []
            for side, opponent in [("home", "away"), ("away", "home")]:
                team = g[side]
                h, _bh = history[team], box_history[team]
                last = h[-10:]
                venue_rows = [r for r in h if r["home"] == (side == "home")][-10:]
                rest = min((day - h[-1]["day"]).days, 14) if h else 7
                road_streak = 0
                for r in reversed(h):
                    if r["home"]:
                        break
                    road_streak += 1
                summaries.append(
                    {
                        "points_for": mean([x["points_for"] for x in last]),
                        "points_against": mean([x["points_against"] for x in last]),
                        "rest": rest,
                        "games14": sum(0 < (day - r["day"]).days <= 14 for r in h),
                        "trend": mean([r["margin"] for r in h[-5:]])
                        - mean([r["margin"] for r in h[-20:]]),
                        "smoothed": (
                            sum(r["margin"] for r in h) + 10 * prior.get(team, 0)
                        )
                        / (len(h) + 10),
                        "played": len(h),
                        "road_streak": road_streak,
                    }
                )
                venue.append(mean([x["margin"] for x in venue_rows]))
            h, a = summaries
            features = [
                h["points_for"] - a["points_for"],
                h["points_against"] - a["points_against"],
                venue[0] - venue[1],
                h["rest"],
                a["rest"],
                h["games14"] - a["games14"],
                h["trend"] - a["trend"],
                h["smoothed"] - a["smoothed"],
                h["played"],
                a["played"],
                abs(rows[i]["x"][0]),
                h["road_streak"] - a["road_streak"],
            ]
            for window in [5, 15]:
                for field in BOX_FIELDS:
                    features.append(
                        mean([r[field] for r in box_history[g["home"]][-window:]])
                        - mean([r[field] for r in box_history[g["away"]][-window:]])
                    )
            features.extend([len(box_history[g["home"]]), len(box_history[g["away"]])])
            rows[i]["x"] += features
            for side, opponent in [("home", "away"), ("away", "home")]:
                code, opp = TEAM_CODES[g[side]], TEAM_CODES[g[opponent]]
                box = boxes.get((str(day), code, opp))
                pending.append((g, side, box))
        for g, side, box in pending:
            own, other = (
                (g["home_score"], g["away_score"])
                if side == "home"
                else (g["away_score"], g["home_score"])
            )
            history[g[side]].append(
                {
                    "day": day,
                    "margin": own - other,
                    "points_for": own,
                    "points_against": other,
                    "home": side == "home",
                }
            )
            if box:
                # Neutral-site source labels can disagree. Do not use the box source's venue label.
                if (box["home"] == "True") != (side == "home"):
                    source_issues.append(
                        {
                            "game_id": g["id"],
                            "side": side,
                            "issue": "venue_label_disagreement",
                        }
                    )
                if (
                    float(box["points"]) != own
                    or float(box["opponent_points"]) != other
                ):
                    source_issues.append(
                        {
                            "game_id": g["id"],
                            "side": side,
                            "issue": "score_mismatch_box_excluded",
                        }
                    )
                    continue
                fga, fta, tov = (
                    float(box[k])
                    for k in ["field_goal_attempts", "free_throw_attempts", "turnovers"]
                )
                poss = fga + 0.44 * fta - float(box["offensive_rebounds"]) + tov
                opponent_side = "away" if side == "home" else "home"
                opp_box = boxes.get(
                    (str(day), TEAM_CODES[g[opponent_side]], TEAM_CODES[g[side]])
                )
                orb_den = (
                    float(box["offensive_rebounds"])
                    + float(opp_box["defensive_rebounds"])
                    if opp_box
                    else 0
                )
                values = {k: float(box[k]) for k in BOX_FIELDS[:3]}
                values.update(
                    turnover_rate=tov / max(1, fga + 0.44 * fta + tov),
                    offensive_rebound_rate=float(box["offensive_rebounds"])
                    / max(1, orb_den),
                    free_throw_rate=fta / max(1, fga),
                    three_point_attempt_rate=float(box["three_point_attempts"])
                    / max(1, fga),
                    pace_est=poss,
                )
                box_history[g[side]].append(values)
                matched += 1
    return matched, source_issues


def fit_weighted(rows, indices, penalty, half_life, iterations=180):
    len(rows)
    centers = [mean([r["x"][i] for r in rows]) for i in indices]
    scales = [
        max(1e-8, math.sqrt(mean([(r["x"][i] - m) ** 2 for r in rows])))
        for i, m in zip(indices, centers)
    ]
    matrix = [
        [1.0] + [(r["x"][i] - m) / s for i, m, s in zip(indices, centers, scales)]
        for r in rows
    ]
    latest = max(r["game"]["day"] for r in rows)
    sample_weights = [
        2 ** (-(latest - r["game"]["day"]).days / half_life) if half_life else 1.0
        for r in rows
    ]
    total_weight = sum(sample_weights)
    weights = [0.0] * len(matrix[0])
    for _ in range(iterations):
        gradient = [0.0] * len(weights)
        for r, x, weight in zip(rows, matrix, sample_weights):
            error = weight * (
                sigmoid(sum(w * v for w, v in zip(weights, x))) - r["game"]["y"]
            )
            for j, value in enumerate(x):
                gradient[j] += error * value
        weights = [
            w - 0.075 * (g / total_weight + (penalty * w if j else 0))
            for j, (w, g) in enumerate(zip(weights, gradient))
        ]
    return {
        "indices": indices,
        "centers": centers,
        "scales": scales,
        "weights": weights,
    }


def tree_value(tree, bins):
    while "feature" in tree:
        tree = (
            tree["left"]
            if bins[tree["feature"]] <= tree["threshold"]
            else tree["right"]
        )
    return tree["value"]


def fit_boosted(
    rows,
    indices,
    depth,
    rounds,
    rate=0.05,
    bins_count=16,
    min_leaf=60,
    l2=10,
    base_model=None,
):
    """Fit small histogram trees with Newton updates for binary log loss."""
    cuts = []
    for feature in indices:
        values = sorted(r["x"][feature] for r in rows)
        cuts.append(
            sorted(
                {
                    values[min(len(values) - 1, len(values) * q // bins_count)]
                    for q in range(1, bins_count)
                }
            )
        )
    matrix = [
        [bisect.bisect_left(c, r["x"][j]) for j, c in zip(indices, cuts)] for r in rows
    ]
    initial = math.log(
        (sum(r["game"]["y"] for r in rows) + 0.5)
        / (len(rows) - sum(r["game"]["y"] for r in rows) + 0.5)
    )
    logits = (
        [math.log(p / (1 - p)) for p in predict(base_model, rows)]
        if base_model
        else [initial] * len(rows)
    )
    trees = []
    for _ in range(rounds):
        probabilities = [sigmoid(x) for x in logits]
        gradients = [r["game"]["y"] - p for r, p in zip(rows, probabilities)]
        hessians = [max(1e-5, p * (1 - p)) for p in probabilities]

        def grow(sample, remaining, gradients, hessians):
            total_g, total_h = (
                sum(gradients[i] for i in sample),
                sum(hessians[i] for i in sample),
            )
            leaf = {"value": max(-3, min(3, total_g / (total_h + l2)))}
            if remaining == 0 or len(sample) < 2 * min_leaf:
                return leaf
            best, split = 0.0, None
            for j, c in enumerate(cuts):
                gs, hs, ns = (
                    [0.0] * (len(c) + 1),
                    [0.0] * (len(c) + 1),
                    [0] * (len(c) + 1),
                )
                for i in sample:
                    b = matrix[i][j]
                    gs[b] += gradients[i]
                    hs[b] += hessians[i]
                    ns[b] += 1
                lg, lh, ln = 0.0, 0.0, 0
                for threshold in range(len(c)):
                    lg, lh, ln = (
                        lg + gs[threshold],
                        lh + hs[threshold],
                        ln + ns[threshold],
                    )
                    if min(ln, len(sample) - ln) < min_leaf:
                        continue
                    gain = (
                        lg * lg / (lh + l2)
                        + (total_g - lg) ** 2 / (total_h - lh + l2)
                        - total_g * total_g / (total_h + l2)
                    )
                    if gain > best:
                        best, split = gain, (j, threshold)
            if split is None:
                return leaf
            j, threshold = split
            left = [i for i in sample if matrix[i][j] <= threshold]
            right = [i for i in sample if matrix[i][j] > threshold]
            return {
                "feature": j,
                "threshold": threshold,
                "left": grow(left, remaining - 1, gradients, hessians),
                "right": grow(right, remaining - 1, gradients, hessians),
            }

        tree = grow(list(range(len(rows))), depth, gradients, hessians)
        trees.append(tree)
        logits = [x + rate * tree_value(tree, b) for x, b in zip(logits, matrix)]
    return {
        "indices": indices,
        "cuts": cuts,
        "initial": initial,
        "trees": trees,
        "rate": rate,
        "base_model": base_model,
    }


def predict_boosted(model, rows):
    matrix = [
        [
            bisect.bisect_left(c, r["x"][j])
            for j, c in zip(model["indices"], model["cuts"])
        ]
        for r in rows
    ]
    initial = (
        [math.log(p / (1 - p)) for p in predict(model["base_model"], rows)]
        if model.get("base_model")
        else [model["initial"]] * len(rows)
    )
    return [
        sigmoid(b + model["rate"] * sum(tree_value(t, x) for t in model["trees"]))
        for b, x in zip(initial, matrix)
    ]


def run(args):
    if args.output.exists():
        raise ValueError("Choose a new experiment output directory.")
    games = load_games(args.input)
    with args.input.open() as stream:
        scores = {
            r["gameId"].zfill(10): (
                float(r["homeScore"] or 0),
                float(r["awayScore"] or 0),
            )
            for r in csv.DictReader(stream)
        }
    for g in games:
        g["home_score"], g["away_score"] = scores[g["id"]]
    rows = build_rows(games, alpha=0.08)
    boxes, hashes = load_boxes(args.boxscores)
    matched, source_issues = add_features(games, rows, boxes)
    print(
        f"Built {len(rows)} rows; matched and checked {matched} team box scores.",
        flush=True,
    )
    groups = {
        "history": list(range(14)),
        "context": list(range(26)),
        "boxscore": list(range(14)) + list(range(26, 44)),
        "full": list(range(44)),
    }
    specs = [
        {"kind": "logistic", "group": group, "penalty": penalty, "half_life": decay}
        for group, penalty, decay in itertools.product(
            groups, [0.001, 0.02], [None, 730]
        )
    ]
    specs += [
        {"kind": "boosted", "group": group, "depth": depth, "rounds": rounds}
        for group, depth, rounds in itertools.product(
            ["context", "full"], [1, 2], [60, 120]
        )
    ]
    if args.residual_only:
        specs = [
            {"kind": "residual", "group": group, "depth": depth, "rounds": rounds}
            for group, depth, rounds in itertools.product(
                ["context", "full"], [1, 2], [30, 60]
            )
        ]
    results, fold_predictions, residual_bases = [], {}, {}
    for index, spec in enumerate(specs):
        scores, probabilities = [], []
        for season in [2023, 2024]:
            train = [r for r in rows if r["game"]["season"] < season]
            valid = [r for r in rows if r["game"]["season"] == season]
            if spec["kind"] == "logistic":
                model = fit_weighted(
                    train, groups[spec["group"]], spec["penalty"], spec["half_life"]
                )
                p = predict(model, valid)
            else:
                if spec["kind"] == "residual" and season not in residual_bases:
                    residual_bases[season] = fit_weighted(
                        train, groups["context"], 0.001, 730
                    )
                base_model = (
                    residual_bases.get(season) if spec["kind"] == "residual" else None
                )
                model = fit_boosted(
                    train,
                    groups[spec["group"]],
                    spec["depth"],
                    spec["rounds"],
                    base_model=base_model,
                )
                p = predict_boosted(model, valid)
            probabilities.extend(p)
            scores.append(metrics(valid, p))
        result = {
            "id": index,
            "spec": spec,
            "folds": scores,
            "validation_log_loss": mean([s["log_loss"] for s in scores]),
        }
        results.append(result)
        fold_predictions[index] = probabilities
        print(json.dumps(result), flush=True)
    # Blends are evaluated only on validation probabilities, before reading test outcomes.
    logistic = min(
        (r for r in results if r["spec"]["kind"] == "logistic"),
        key=lambda r: r["validation_log_loss"],
        default=None,
    )
    boosted = min(
        (r for r in results if r["spec"]["kind"] == "boosted"),
        key=lambda r: r["validation_log_loss"],
        default=None,
    )
    validation = [
        r for season in [2023, 2024] for r in rows if r["game"]["season"] == season
    ]
    for weight in [0.25, 0.5, 0.75] if logistic and boosted else []:
        p = [
            weight * a + (1 - weight) * b
            for a, b in zip(
                fold_predictions[logistic["id"]], fold_predictions[boosted["id"]]
            )
        ]
        n = sum(r["game"]["season"] == 2023 for r in validation)
        scores = [metrics(validation[:n], p[:n]), metrics(validation[n:], p[n:])]
        results.append(
            {
                "id": len(results),
                "spec": {
                    "kind": "blend",
                    "logistic": logistic["id"],
                    "boosted": boosted["id"],
                    "weight": weight,
                },
                "folds": scores,
                "validation_log_loss": mean([s["log_loss"] for s in scores]),
            }
        )
    # Include the prior-round candidate in this round's validation comparison.
    prior = json.loads(args.prior.joinpath("metrics.json").read_text())
    prior_score = (
        prior["winner"]["mean_validation_log_loss"]
        if "winner" in prior
        else min(
            prior["selected"]["validation_log_loss"], prior["prior_validation_log_loss"]
        )
    )
    selected = min(results, key=lambda r: r["validation_log_loss"])
    promote = selected["validation_log_loss"] < prior_score
    train, test = (
        [r for r in rows if r["game"]["season"] <= 2024],
        [r for r in rows if r["game"]["season"] == 2025],
    )

    def fitted(spec):
        if spec["kind"] == "logistic":
            model = fit_weighted(
                train, groups[spec["group"]], spec["penalty"], spec["half_life"]
            )
            return predict(model, test), model
        if spec["kind"] in ["boosted", "residual"]:
            base_model = (
                fit_weighted(train, groups["context"], 0.001, 730)
                if spec["kind"] == "residual"
                else None
            )
            model = fit_boosted(
                train,
                groups[spec["group"]],
                spec["depth"],
                spec["rounds"],
                base_model=base_model,
            )
            return predict_boosted(model, test), model
        pa, ma = fitted(results[spec["logistic"]]["spec"])
        pb, mb = fitted(results[spec["boosted"]]["spec"])
        return [
            spec["weight"] * a + (1 - spec["weight"]) * b for a, b in zip(pa, pb)
        ], {"spec": spec, "logistic": ma, "boosted": mb}

    if promote:
        p, model = fitted(selected["spec"])
    else:
        old = {
            r["game_id"]: float(r["candidate_probability"])
            for r in csv.DictReader(args.prior.joinpath("test_predictions.csv").open())
        }
        p, model = (
            [old[r["game"]["id"]] for r in test],
            (
                prior["fitted_logistic"]
                if "fitted_logistic" in prior
                else prior["fitted_model"]
            ),
        )
    baseline = {r["game_id"]: r for r in csv.DictReader(args.baseline.open())}
    previous = {
        r["game_id"]: r
        for r in csv.DictReader(args.prior.joinpath("test_predictions.csv").open())
    }
    if {r["game"]["id"] for r in test} != set(baseline) or any(
        r["game"]["y"] != int(baseline[r["game"]["id"]]["home_win"]) for r in test
    ):
        raise ValueError("Historical test identity mismatch.")
    p0 = [float(baseline[r["game"]["id"]]["probability_logistic_C0.1"]) for r in test]
    p1 = [float(previous[r["game"]["id"]]["candidate_probability"]) for r in test]
    summary = {
        "selected": selected,
        "promoted_on_validation": promote,
        "prior_validation_log_loss": prior_score,
        "test": {
            "candidate": metrics(test, p),
            "previous_candidate": metrics(test, p1),
            "original": metrics(test, p0),
        },
        "fitted_model": model,
        "features": FEATURE_NAMES + EXTRA_NAMES,
        "matched_team_boxscores": matched,
        "source_issues": source_issues,
        "boxscore_sha256": hashes,
        "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "candidates": results,
        "production_model_replaced": False,
        "caveat": "Historical test already inspected. Selection uses only the two earlier validation seasons. No new untouched test claim.",
    }
    args.output.mkdir(parents=True)
    (args.output / "metrics.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "paired_uncertainty.json").write_text(
        json.dumps(paired_uncertainty(test, p, p0), indent=2) + "\n"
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
    with (args.output / "validation_candidates.json").open("w") as stream:
        json.dump(
            sorted(results, key=lambda r: r["validation_log_loss"]), stream, indent=2
        )
    (args.output / "_SUCCESS").write_text(
        "Selected on validation; test game identities checked.\n"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in summary.items()
                if k in ["selected", "test", "promoted_on_validation"]
            },
            indent=2,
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
    parser.add_argument("--boxscores", type=Path, default=Path("data/csv/boxscorelab"))
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("reports/result_prediction/test_predictions.csv"),
    )
    parser.add_argument(
        "--prior", type=Path, default=Path("reports/result_prediction_experiment_v2")
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--residual-only", action="store_true")
    run(parser.parse_args())
