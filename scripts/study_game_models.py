"""Compare the ways to predict the home margin and the win chance, on rolling seasons, and save the results.

Run from the repository root, in the root .venv: python scripts/study_game_models.py game_features.csv reports/game_models
The first file is an export of the table game_features (docs/MODELS.md has the command). The run takes about 2 minutes.

Each season from 2021-22 to 2024-25 is scored by models that saw only earlier seasons. The settings of each family are
chosen again for each scored season, on rolling seasons inside its train rows, so the scored season never helps to
choose them. The test season 2025-26 takes no part.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.stats import norm
from scipy.stats import t as student_t
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import ElasticNet, HuberRegressor, Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score, log_loss, precision_score,
                             recall_score, roc_auc_score)
from sklearn.neighbors import KNeighborsRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.svm import SVR
from sklearn.tree import DecisionTreeRegressor

FIRST_SEASON, FIRST_SCORED, LAST_SCORED = 2019, 2021, 2024
SEED, DRAWS = 42, 2000
# The value of the players. Before 31 December 2026, this study tested diff_impact here (reports/game_models).
NEW, TARGET = 'diff_lineup_value', 'home_margin'
USED = 'Linear regression'


def scaled(model):
    return make_pipeline(SimpleImputer(), StandardScaler(), model)


def plain(model):
    return make_pipeline(SimpleImputer(), model)


# The settings that each family can choose from.
FAMILIES = {
    USED: [lambda: scaled(LinearRegression())],
    'Ridge': [lambda a=a: scaled(Ridge(a)) for a in (1, 10, 100, 300, 1000)],
    'Lasso': [lambda a=a: scaled(Lasso(a)) for a in (.01, .03, .1, .3)],
    'Elastic net': [lambda a=a: scaled(ElasticNet(alpha=a, l1_ratio=.5)) for a in (.01, .03, .1, .3)],
    'Huber (robust loss)': [lambda e=e: scaled(HuberRegressor(epsilon=e, max_iter=500)) for e in (1.1, 1.35, 2)],
    'Polynomial (squares and products)': [
        lambda a=a: make_pipeline(SimpleImputer(), StandardScaler(), PolynomialFeatures(2, include_bias=False),
                                  StandardScaler(), Ridge(a)) for a in (300, 3000)],
    'k nearest neighbours': [lambda k=k: scaled(KNeighborsRegressor(k)) for k in (50, 100, 200)],
    'Support vectors': [lambda k=k, c=c: scaled(SVR(kernel=k, C=c, gamma=.01, epsilon=1))
                        for k, c in (('linear', .1), ('rbf', 1), ('rbf', 10))],
    'Neural network': [lambda a=a: scaled(MLPRegressor(hidden_layer_sizes=(16,), alpha=a, max_iter=100,
                                                       early_stopping=True, random_state=SEED)) for a in (1, 10)],
    'Decision tree': [lambda d=d, n=n: plain(DecisionTreeRegressor(max_depth=d, min_samples_leaf=n, random_state=SEED))
                      for d in (3, 4, 5) for n in (30, 100)],
    'Random forest (bagging)': [
        lambda n=n, f=f: plain(RandomForestRegressor(200, min_samples_leaf=n, max_features=f, n_jobs=2,
                                                     random_state=SEED)) for n in (15, 40) for f in (.3, .7)],
    'Gradient boosting': [
        lambda d=d, n=n: plain(HistGradientBoostingRegressor(max_depth=d, max_iter=n, learning_rate=.04,
                                                             l2_regularization=10, early_stopping=False,
                                                             random_state=SEED))
        for d in (2, 3) for n in (75, 150, 300)],
}


def rolling(rows, features, make, seasons):
    """Return the predictions of each season, from a model of the earlier seasons."""
    parts = []
    for season in seasons:
        train, scored = rows[rows.season_start < season], rows[rows.season_start == season]
        parts.append(pd.Series(make().fit(train[features], train[TARGET]).predict(scored[features]), scored.index))
    return pd.concat(parts)


def nested(rows, features, settings, season):
    """Choose the setting on the seasons before the scored one. Return its number, model and out-of-season predictions."""
    earlier = rows[rows.season_start < season]
    inner = range(FIRST_SEASON+1, season)
    trials = [rolling(earlier, features, make, inner) for make in settings]
    errors = [(earlier[TARGET].loc[trial.index]-trial).abs().groupby(earlier.season_start).mean().mean()
              for trial in trials]
    best = int(np.argmin(errors))
    return best, settings[best]().fit(earlier[features], earlier[TARGET]), trials[best]


def day_draws(days):
    """Return how often each game counts in each random draw of game days."""
    _, day_of = np.unique(days, return_inverse=True)
    count = day_of.max()+1
    return np.random.default_rng(SEED).multinomial(count, np.full(count, 1/count), DRAWS)[:, day_of]


def interval(gaps, draws):
    means = draws@np.asarray(gaps)/draws.sum(axis=1)
    return [round(float(value), 4) for value in np.quantile(means, [.025, .975])]


def margin_scores(rows, predicted, reference, draws):
    actual = rows[TARGET]
    gain = (actual-reference).abs()-(actual-predicted).abs()
    by_season = gain.groupby(rows.season_start).mean()
    errors = (actual-predicted).abs().groupby(rows.season_start).mean()
    return {'mae': (actual-predicted).abs().mean(), 'mae_of_seasons': errors.round(3).to_dict(),
            'spread_of_seasons': errors.std(ddof=1), 'rmse': np.sqrt(((actual-predicted)**2).mean()),
            'r2': 1-((actual-predicted)**2).sum()/((actual-actual.mean())**2).sum(),
            'winners': ((predicted > 0) == (actual > 0)).mean(),
            'gain': gain.mean(), 'gain_interval': interval(gain, draws),
            'gain_of_seasons': by_season.round(3).to_dict(), 'seasons_better': int((by_season > 0).sum())}


def chance_scores(won, chance):
    said = chance >= .5
    bins = np.minimum((chance*10).astype(int), 9)
    ece = sum((bins == b).sum()*abs(chance[bins == b].mean()-won[bins == b].mean()) for b in np.unique(bins))/len(won)
    return {'log_loss': log_loss(won, chance), 'brier': brier_score_loss(won, chance), 'ece': ece,
            'roc_auc': roc_auc_score(won, chance), 'pr_auc': average_precision_score(won, chance),
            'accuracy': (said == won).mean(), 'precision': precision_score(won, said),
            'recall': recall_score(won, said), 'f1': f1_score(won, said),
            'precision_away_wins': precision_score(~won, ~said), 'recall_away_wins': recall_score(~won, ~said)}


def chances(earlier, out_of_season, margins):
    """Turn margins into win chances in 5 ways, from the out-of-season predictions of the earlier seasons."""
    actual = earlier[TARGET].loc[out_of_season.index]
    errors, won = actual-out_of_season, actual > 0
    last = errors[earlier.season_start.loc[errors.index] == earlier.season_start.max()]
    freedom, _, width = student_t.fit(last, floc=0)
    platt = LogisticRegression().fit(out_of_season.to_numpy()[:, None], won)
    steps = IsotonicRegression(out_of_bounds='clip', y_min=.02, y_max=.98).fit(out_of_season, won)
    return {'Normal, errors of the last season (used)': norm.cdf(margins/last.std(ddof=1)),
            'Normal, errors of every earlier season': norm.cdf(margins/errors.std(ddof=1)),
            'Student t (fatter tails)': student_t.cdf(margins/width, freedom),
            'Platt': platt.predict_proba(margins[:, None])[:, 1], 'Isotonic': steps.predict(margins)}


def collinearity(rows, features):
    """Return the variance inflation factor of each input and the condition number of the scaled inputs."""
    values = StandardScaler().fit_transform(SimpleImputer().fit_transform(rows[features]))
    correlation = np.corrcoef(values, rowvar=False)
    factors = np.diag(np.linalg.inv(correlation))
    return {'variance_inflation': dict(zip(features, factors.round(1).tolist())),
            'condition_number': float(np.linalg.cond(values))}


def study(rows, features):
    scored = rows[rows.season_start >= FIRST_SCORED]
    draws = day_draws(scored.game_date.to_numpy())
    predicted, train_error, chosen, chance_parts = {}, {}, {}, {}
    without = [name for name in features if name != NEW]
    for season in range(FIRST_SCORED, LAST_SCORED+1):
        earlier, now = rows[rows.season_start < season], rows[rows.season_start == season]
        inner = {}
        for family, settings in FAMILIES.items():
            number, model, inner[family] = nested(rows, features, settings, season)
            chosen.setdefault(family, []).append(number)
            predicted.setdefault(family, []).append(pd.Series(model.predict(now[features]), now.index))
            train_error.setdefault(family, []).append((earlier[TARGET]-model.predict(earlier[features])).abs().mean())
        names = [USED, 'Random forest (bagging)', 'Gradient boosting']
        table = pd.DataFrame({name: inner[name] for name in names})
        now_table = pd.DataFrame({name: predicted[name][-1] for name in names})
        weights = LinearRegression(positive=True).fit(table, earlier[TARGET].loc[table.index])
        predicted.setdefault('Mean of linear, forest and boosting', []).append(now_table.mean(axis=1))
        predicted.setdefault('Stacking of linear, forest and boosting', []).append(
            pd.Series(weights.predict(now_table), now.index))
        old = nested(rows, without, FAMILIES[USED], season)
        predicted.setdefault(f'Linear regression, without {NEW}', []).append(
            pd.Series(old[1].predict(now[without]), now.index))
        sources = {f'with {NEW}': (inner[USED], predicted[USED][-1]),
                   f'without {NEW}': (old[2], predicted[f'Linear regression, without {NEW}'][-1])}
        for source, (out_of_season, margins) in sources.items():
            for name, values in chances(earlier, out_of_season, margins.to_numpy()).items():
                chance_parts.setdefault((source, name), []).append(pd.Series(values, now.index))
    predicted = {name: pd.concat(parts) for name, parts in predicted.items()}
    families = {name: margin_scores(scored, values, predicted[USED], draws) for name, values in predicted.items()}
    for name, errors in train_error.items():
        families[name] |= {'train_mae': np.mean(errors), 'settings_tried': len(FAMILIES[name]),
                           'setting_of_each_season': chosen[name]}
    won = scored[TARGET].to_numpy() > 0
    losses, steps = {}, {}
    for (source, name), parts in chance_parts.items():
        chance = pd.concat(parts).to_numpy()
        losses[(source, name)] = -np.where(won, np.log(chance), np.log(1-chance))
        steps.setdefault(source, {})[name] = chance_scores(won, chance)
    used = 'Normal, errors of the last season (used)'
    for (source, name), loss in losses.items():
        gap = losses[(source, used)]-loss
        steps[source][name] |= {'log_loss_saved': gap.mean(), 'log_loss_saved_interval': interval(gap, draws)}
    new_input = losses[(f'without {NEW}', used)]-losses[(f'with {NEW}', used)]
    old = margin_scores(scored, predicted[USED], predicted[f'Linear regression, without {NEW}'], draws)
    seasons = pd.Series(new_input, scored.index).groupby(scored.season_start).mean()
    return {'games': len(scored), 'seasons': [FIRST_SCORED, LAST_SCORED], 'inputs': features, 'families': families,
            'new_input': {**old, 'log_loss_saved': new_input.mean(),
                          'log_loss_saved_interval': interval(new_input, draws),
                          'log_loss_saved_of_seasons': seasons.round(4).to_dict()},
            'win_chance': steps, 'collinearity': collinearity(rows, features)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('features', type=Path)
    parser.add_argument('output', type=Path)
    arguments = parser.parse_args()
    config = yaml.safe_load((Path(__file__).resolve().parents[1]/'backend'/'config.yaml').read_text(encoding='utf-8'))
    spec = next(model for model in config['training']['models'] if model['name'] == 'game_result')
    rows = pd.read_csv(arguments.features, dtype={'game_id': str}, parse_dates=['game_date'])
    rows = rows[rows.season_start.between(FIRST_SEASON, LAST_SCORED) & rows[TARGET].notna()]
    rows = rows.sort_values(['game_date', 'game_id'], ignore_index=True)
    arguments.output.mkdir(parents=True)  # an old result stays
    result = study(rows, spec['features'])
    text = json.dumps(result, indent=1, default=lambda value: value.item())
    (arguments.output/'metrics.json').write_text(text+'\n', encoding='utf-8')
    for name, score in sorted(result['families'].items(), key=lambda item: item[1]['mae']):
        print(f"{name:42s} {score['mae']:.3f} gain {score['gain']:+.3f} {score['gain_interval']} "
              f"better in {score['seasons_better']} of 4")


if __name__ == '__main__':
    main()
