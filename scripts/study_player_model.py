"""Compare player models with rolling seasons: each season is scored by models that learned only from earlier seasons.

The script reads the table player_features as a CSV file and changes no table. From the repository root, export it with:
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "COPY (SELECT * FROM player_features
WHERE season_start >= 2014) TO STDOUT WITH CSV HEADER"' > player_features.csv
Usage: python scripts/study_player_model.py player_features.csv reports/player_model_new [--test] [--trees]
--trees adds the slow families. --test scores the old and the new inputs on the test season: use it once, at the end.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

TARGETS = ["points", "rebounds_total", "assists", "minutes"]
SEASONS = range(2020, 2025)
TEST_SEASON = 2025
FIRST_SEASON = 2019  # the first season with injury reports
CONTEXT = ["home", "history_count", "rest_days"]
WINDOW_STATS = ["points", "rebounds_total", "assists", "steals", "blocks", "turnovers", "field_goals_attempted", "minutes"]
DECAYED = ["points", "rebounds_total", "assists", "field_goals_attempted", "minutes"]
OLD = CONTEXT + [f"{stat}_last{games}" for stat in WINDOW_STATS for games in (5, 10)]
FORM = CONTEXT + [f"{stat}_decay{games}" for stat in DECAYED for games in (3, 12, 50)] + ["last_minutes"]
NEW = [*FORM, "minutes_scale", *[f"{stat}_scaled" for stat in DECAYED]]
SEED = 42
DRAWS = 2000
RANGE_BINS = 8


def linear(model):
    return make_pipeline(SimpleImputer(), StandardScaler(), model)


class OneByOne:
    """Fit 1 boosted model for each target."""

    def __init__(self, loss):
        self.loss = loss

    def fit(self, x, y):
        self.models = [
            HistGradientBoostingRegressor(
                loss=self.loss, max_iter=120, learning_rate=0.08, max_leaf_nodes=15, min_samples_leaf=100,
                l2_regularization=10, early_stopping=False, random_state=SEED,
            ).fit(x, y[target])
            for target in y
        ]
        return self

    def predict(self, x):
        return np.column_stack([model.predict(x) for model in self.models])


class MinutesTimesRate:
    """The 2-stage model: a ridge for the minutes, times a ridge for each statistic in 1 minute."""

    def fit(self, x, y):
        self.scale = make_pipeline(SimpleImputer(), StandardScaler()).fit(x)
        z, minutes = self.scale.transform(x), y["minutes"]
        self.minutes = Ridge(1).fit(z, minutes)
        self.rates = Ridge(1).fit(z, y[TARGETS[:3]].div(minutes, axis=0), sample_weight=minutes)
        return self

    def predict(self, x):
        z = self.scale.transform(x)
        minutes = np.maximum(self.minutes.predict(z), 1)[:, None]
        return np.hstack([np.maximum(self.rates.predict(z), 0) * minutes, minutes])


MODELS = {
    "ridge, old 19 inputs from 2014 (the old model)": (lambda: linear(Ridge(1)), OLD, 2014),
    "ridge, old 19 inputs": (lambda: linear(Ridge(1)), OLD, FIRST_SEASON),
    "ridge, decayed averages": (lambda: linear(Ridge(1)), FORM, FIRST_SEASON),
    "ridge, new 25 inputs (chosen)": (lambda: linear(Ridge(1)), NEW, FIRST_SEASON),
    "elastic net, new inputs": (lambda: linear(ElasticNet(alpha=0.01, l1_ratio=0.5)), NEW, FIRST_SEASON),
    "lasso, new inputs": (lambda: linear(ElasticNet(alpha=0.02, l1_ratio=1.0)), NEW, FIRST_SEASON),
    "minutes times rate, new inputs": (MinutesTimesRate, NEW, FIRST_SEASON),
}
TREES = {
    "random forest, new inputs": (
        lambda: linear(
            RandomForestRegressor(60, max_depth=12, min_samples_leaf=40, max_features=0.4, max_samples=0.5, n_jobs=2, random_state=SEED)
        ),
        NEW,
        FIRST_SEASON,
    ),
    "gradient boosting, new inputs": (lambda: OneByOne("squared_error"), NEW, FIRST_SEASON),
    "gradient boosting on the absolute error, new inputs": (lambda: OneByOne("absolute_error"), NEW, FIRST_SEASON),
}
RULES = {"last 10 games": "last10", "decay 3": "decay3", "decay 6 (best simple rule)": "decay6", "decay 12": "decay12", "decay 50": "decay50"}


def scored_rows(rows, seasons):
    return pd.concat([rows[rows["season_start"] == season] for season in seasons])


def rolling(rows, seasons, make, inputs, first):
    """Return the predictions of each season, from a model of the earlier seasons."""
    parts = []
    for season in seasons:
        train = rows[(rows["season_start"] >= first) & (rows["season_start"] < season)]
        model = make().fit(train[inputs], train[TARGETS])
        parts.append(np.maximum(model.predict(rows.loc[rows["season_start"] == season, inputs]), 0))
    return np.vstack(parts)


def interval(values, days):
    """Return the mean and its 95% interval, from random draws of game days."""
    table = pd.Series(values, index=days.to_numpy()).groupby(level=0).agg(["sum", "count"])
    drawn = np.random.default_rng(SEED).integers(len(table), size=(DRAWS, len(table)))
    means = table["sum"].to_numpy()[drawn].sum(1) / table["count"].to_numpy()[drawn].sum(1)
    return [round(float(value), 4) for value in (np.mean(values), *np.percentile(means, [2.5, 97.5]))]


def scores(actual, predicted, seasons):
    """Return the mean of the season scores of each target, and the MAE of each season."""
    errors = pd.DataFrame(np.asarray(actual) - predicted, columns=TARGETS).groupby(np.asarray(seasons))
    mae = errors.agg(lambda e: e.abs().mean())
    rmse = errors.agg(lambda e: np.sqrt((e**2).mean()))
    return {
        target: {
            "mae": round(float(mae[target].mean()), 4),
            "rmse": round(float(rmse[target].mean()), 4),
            "seasons": {str(season): round(float(value), 4) for season, value in mae[target].items()},
        }
        for target in TARGETS
    }


def gains(actual, days, old, new):
    """Return how much smaller the absolute and the squared errors of new are, with 95% intervals."""
    answer = {}
    for index, target in enumerate(TARGETS):
        a, b = actual[target].to_numpy() - old[:, index], actual[target].to_numpy() - new[:, index]
        answer[target] = {"mae": interval(np.abs(a) - np.abs(b), days), "squared": interval(a**2 - b**2, days)}
    return answer


def floor(rows, scored, predicted):
    """Replace a part of the forecast with what nobody knows before the game, to see where the error comes from.

    level is the rate of the player in his 20 closest games of the season, before and after this one.
    """
    ordered = rows.sort_values("game_date")
    games = ordered.groupby(["player_id", "season_start"])
    near = {t: games[t].transform(lambda s: s.rolling(21, center=True, min_periods=6).sum()) - ordered[t] for t in TARGETS}
    count = games["minutes"].transform(lambda s: s.rolling(21, center=True, min_periods=6).count()) - 1
    minutes, model_minutes = scored["minutes"], np.maximum(predicted[:, 3], 1)
    answer = {}
    for index, target in enumerate(TARGETS[:3]):
        actual = scored[target]
        level = (near[target] / near["minutes"]).reindex(scored.index)
        guesses = {
            "the model": predicted[:, index],
            "real minutes, model rate": predicted[:, index] / model_minutes * minutes,
            "model minutes, real rate": actual / minutes * model_minutes,
            "model minutes, level from past and later games": level * model_minutes,
            "level and minutes from past and later games": (near[target] / count).reindex(scored.index),
            "real minutes, level from past and later games": level * minutes,
        }
        answer[target] = {name: round(float((actual - guess).abs().mean()), 3) for name, guess in guesses.items()}
    return answer


def groups(scored, old, new):
    """Return the points error and the points bias (predicted minus real) of the 2 models in groups of rows."""
    usual = scored["minutes_decay12"]
    cuts = {
        "usual minutes": pd.cut(usual, [0, 18, 28, 48]),
        "minutes_scale (above 1: team mates are missing)": pd.cut(scored["minutes_scale"], [0, 0.8, 0.9, 1, 1.1, 1.3, 2]),
    }
    table = pd.DataFrame({"rows": 1, "share_of_error": np.abs(scored["points"] - new[:, 0])}, index=scored.index)
    for name, predicted in (("old", old), ("new", new)):
        for index, target in ((0, "points"), (3, "minutes")):
            table[f"{name}_{target}_mae"] = (scored[target] - predicted[:, index]).abs()
            table[f"{name}_{target}_bias"] = predicted[:, index] - scored[target]
    answer = {}
    for name, cut in cuts.items():
        grouped = table.groupby(cut.astype(str))
        means = grouped.mean().round(3)
        means["rows"] = grouped.size()
        means["share_of_error"] = (grouped["share_of_error"].sum() / table["share_of_error"].sum()).round(3)
        answer[name] = means.to_dict("index")
    return answer


def range_rules(errors, predicted):
    """Return the 2 rules of the 80% range, learned from the errors of an earlier season.

    fixed is the rule of the app: 1.6 times the MAE on each side. grouped takes the 10% and the 90% points of the errors
    of the predictions of the same size.
    """
    fixed = 1.28 * 1.25 * np.abs(errors).mean()
    edges = np.quantile(predicted, np.linspace(0, 1, RANGE_BINS + 1))[1:-1]
    place = np.digitize(predicted, edges)
    points = np.array([np.quantile(errors[place == group], [0.1, 0.9]) for group in range(RANGE_BINS)])
    return {
        "fixed": lambda p: (np.maximum(p - fixed, 0), p + fixed),
        "grouped": lambda p: tuple(np.maximum(p + points[np.digitize(p, edges)].T, 0)),
    }


def ranges(scored, predicted, seasons):
    """Score the 80% ranges of each season with the errors of the season before it."""
    parts = []
    season = scored["season_start"].to_numpy()
    for year in seasons:
        before, now = season == year - 1, season == year
        for index, target in enumerate(TARGETS):
            actual = scored[target].to_numpy()
            rules = range_rules(actual[before] - predicted[before, index], predicted[before, index])
            guess, real = predicted[now, index], actual[now]
            size = pd.qcut(guess, 4, labels=["lowest quarter", "second", "third", "highest quarter"]).astype(str)
            for rule, limits in rules.items():
                low, high = limits(guess)
                # The Winkler score: the width, plus 10 times the distance of a result outside the range. Lower is better.
                missed = np.maximum(low - real, 0) + np.maximum(real - high, 0)
                parts.append(
                    pd.DataFrame(
                        {
                            "target": target, "rule": rule, "size": size, "inside": (real >= low) & (real <= high),
                            "width": high - low, "winkler": high - low + 10 * missed,
                        }
                    )
                )
    table = pd.concat(parts)
    answer = {}
    for (target, rule), part in table.groupby(["target", "rule"]):
        answer.setdefault(target, {})[rule] = {
            "coverage": round(float(part["inside"].mean()), 3),
            "width": round(float(part["width"].mean()), 2),
            "winkler": round(float(part["winkler"].mean()), 2),
            "coverage_by_prediction": part.groupby("size")["inside"].mean().round(3).to_dict(),
        }
    return answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--trees", action="store_true")
    options = parser.parse_args()
    if options.output.exists():
        parser.error(f"{options.output} exists. Choose a new folder.")
    rows = pd.read_csv(options.table, dtype={"game_id": str, "player_id": str, "team_id": str}, parse_dates=["game_date"])
    last = TEST_SEASON if options.test else max(SEASONS)
    rows = rows[(rows["season_start"] >= 2014) & (rows["season_start"] <= last)].reset_index(drop=True)
    results = {}
    old_name, new_name = "ridge, old 19 inputs from 2014 (the old model)", "ridge, new 25 inputs (chosen)"
    for name, seasons in {"rolling seasons": list(SEASONS), "test season": [TEST_SEASON]}.items():
        if name == "test season" and not options.test:
            continue
        scored = scored_rows(rows, seasons)
        chosen = MODELS | (TREES if options.trees else {}) if name == "rolling seasons" else {n: MODELS[n] for n in (old_name, new_name)}
        predictions = {rule: scored[[f"{t}_{suffix}" for t in TARGETS]].to_numpy() for rule, suffix in RULES.items()}
        for model, (make, inputs, first) in chosen.items():
            predictions[model] = rolling(rows, seasons, make, inputs, first)
            print(name, model, flush=True)
        new = predictions[new_name]
        answer = {
            "rows": len(scored),
            "scores": {n: scores(scored[TARGETS], p, scored["season_start"]) for n, p in predictions.items()},
            "gain_of_the_new_inputs": {
                n: gains(scored, scored["game_date"], predictions[n], new)
                for n in (old_name, "last 10 games", "decay 6 (best simple rule)")
            },
            "groups": groups(scored, predictions[old_name], new),
        }
        if name == "rolling seasons":
            answer["where_the_error_comes_from"] = floor(rows, scored, new)
            answer["ranges"] = ranges(scored, new, seasons[1:])
            answer["ranges_old"] = ranges(scored, predictions[old_name], seasons[1:])
        results[name] = answer
    options.output.mkdir(parents=True)
    (options.output / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
