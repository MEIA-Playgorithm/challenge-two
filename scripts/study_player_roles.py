"""Learn the roles of the players from data, and test if the learned roles say who takes the minutes of a missing player.

1. The groups: player-season profiles for 36 minutes. K-means, agglomerative clustering, Gaussian mixtures and DBSCAN
   are compared by silhouette and by stability (adjusted Rand index). PCA gives the map with 2 axes.
2. The purpose: when a player with many minutes misses a game, do the teammates with his learned role take more of
   his minutes than the teammates with his position? A role comes only from games on earlier days.

Run from the repository root: python scripts/study_player_roles.py reports/player_roles
Every choice uses the seasons up to 2024-25. Only the last step, --test, reads the season 2025-26.
It reads data/processed/ and refuses to overwrite an output folder.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import RobustScaler, StandardScaler

from study_game_data import read_table

SEED = 42
# data/processed/ starts in 2019-20.
FIRST_SEASON, LAST_SEASON, TEST_SEASON = 2019, 2024, 2025
# The roles of a season come from the profiles of up to 5 seasons before it.
FIT_SEASONS = 5
PROFILE_MINUTES = 500
FEATURES = ['shots', 'three_share', 'free_throw_rate', 'rebounds', 'assists', 'steals', 'blocks', 'turnovers']
TOTALS = {'field_goals_attempted': 'fga', 'three_pointers_attempted': 'tpa', 'free_throws_attempted': 'fta',
          'rebounds_total': 'reb', 'assists': 'ast', 'steals': 'stl', 'blocks': 'blk', 'turnovers': 'tov',
          'points': 'pts', 'minutes': 'min'}
KS = range(2, 9)
PAIRS = 20
# The rule for K, fixed before the run: the best silhouette among the K from 3 with a mean Rand index of 0.8 or more.
# K = 2 only splits big men from the others, which the position already does.
FEWEST_ROLES, STABLE = 3, 0.8
# A missing player: 24 usual minutes, played the last game of the team, and does not play this one.
MISSING_MINUTES, EARLIER_GAMES, RECENT_GAMES = 24, 10, 10
ROLE_MINUTES = 200
DRAWS = 2000
POSITIONS = ['G', 'F', 'C']


def rates(totals):
    """Return the profile of each row of totals: volumes for 36 minutes, and the mix of the shots."""
    per_36 = 36/totals['min']
    attempts = totals['fga'].clip(lower=1)
    return pd.DataFrame({
        'shots': totals['fga']*per_36, 'three_share': totals['tpa']/attempts, 'free_throw_rate': totals['fta']/attempts,
        'rebounds': totals['reb']*per_36, 'assists': totals['ast']*per_36, 'steals': totals['stl']*per_36,
        'blocks': totals['blk']*per_36, 'turnovers': totals['tov']*per_36})[FEATURES]


def load(folder, last_season):
    columns = [*TOTALS, 'player_id', 'game_id', 'team_id', 'game_date', 'season_start', 'game_type',
               'starting_position', 'first_name', 'last_name']
    rows = read_table(folder, 'player_games', columns)
    rows = rows[(rows.game_type == 'Regular Season') & rows.season_start.between(FIRST_SEASON, last_season)]
    rows = rows[(rows.minutes > 0) & rows.team_id.notna()].rename(columns=TOTALS)
    rows[list(TOTALS.values())] = rows[list(TOTALS.values())].fillna(0)
    rows['day'] = pd.to_datetime(rows.game_date).dt.normalize()
    rows['name'] = rows.first_name.fillna('')+' '+rows.last_name.fillna('')
    return rows.drop(columns=['game_type', 'game_date', 'first_name', 'last_name']).sort_values(
        ['day', 'game_id', 'team_id', 'player_id']).reset_index(drop=True)


def season_profiles(rows):
    totals = rows.groupby(['player_id', 'season_start'])[list(TOTALS.values())].sum()
    totals = totals[totals['min'] >= PROFILE_MINUTES]
    return rates(totals).join(rows.groupby(['player_id', 'season_start'])['name'].last()).join(
        (36*totals['pts']/totals['min']).rename('points')).reset_index()


def fixed_role(points, rebounds, assists, position):
    """The rules of backend/src/ai/prediction/roles.py."""
    return np.select([assists >= 5.5, (rebounds >= 9.5) | (position == 'C'), points >= 19],
                     ['Creator', 'Interior big', 'Scoring wing'], 'Connector')


def nearest(centres, x):
    return ((x[:, None]-centres[None])**2).sum(axis=2).argmin(axis=1)


def groups(method, k, x, seed=SEED):
    """Fit on x and return the labels of x and a function that labels new rows."""
    if method == 'k-means':
        model = KMeans(k, n_init=10, random_state=seed).fit(x)
        return model.labels_, model.predict
    if method == 'gaussian mixture':
        model = GaussianMixture(k, covariance_type='full', n_init=3, reg_covar=1e-3, random_state=seed).fit(x)
        return model.predict(x), model.predict
    # Agglomerative clustering cannot label a new row, so a new row takes the nearest centre.
    labels = AgglomerativeClustering(k).fit_predict(x)
    centres = np.array([x[labels == label].mean(axis=0) for label in range(k)])
    return labels, lambda new: nearest(centres, new)


def stability(method, k, x, rng):
    """Fit on 2 random halves, label every row with both, and compare. Return the mean and the lowest tenth."""
    scores = []
    for pair in range(PAIRS):
        order = rng.permutation(len(x))
        first, second = np.array_split(order, 2)
        scores.append(adjusted_rand_score(groups(method, k, x[first], pair)[1](x),
                                          groups(method, k, x[second], pair)[1](x)))
    return float(np.mean(scores)), float(np.quantile(scores, 0.1))


def compare_methods(x, rng):
    results = []
    for method in ('k-means', 'agglomerative', 'gaussian mixture'):
        for k in KS:
            labels, _ = groups(method, k, x)
            mean, low = stability(method, k, x, rng)
            row = {'method': method, 'k': k, 'silhouette': round(float(silhouette_score(x, labels)), 3),
                   'rand_halves': round(mean, 3), 'rand_halves_low': round(low, 3),
                   'smallest_group': round(float(np.bincount(labels).min()/len(x)), 3)}
            if method == 'k-means':
                row['sse'] = round(float(KMeans(k, n_init=10, random_state=SEED).fit(x).inertia_), 1)
            results.append(row)
    return results


def compare_scaling(raw):
    """How much each scaling lets 1 stat decide the distance, and how far the groups move from the z-score ones."""
    base = groups('k-means', 4, StandardScaler().fit_transform(raw))[0]
    out = {}
    for name, scaled in (('none', raw), ('z-score', StandardScaler().fit_transform(raw)),
                         ('robust', RobustScaler().fit_transform(raw))):
        labels, _ = groups('k-means', 4, scaled)
        share = scaled.var(axis=0)/scaled.var(axis=0).sum()
        out[name] = {'silhouette_in_its_own_space': round(float(silhouette_score(scaled, labels)), 3),
                     'rand_with_z_score': round(float(adjusted_rand_score(base, labels)), 3),
                     'share_of_the_distance': dict(zip(FEATURES, share.round(3).tolist()))}
    return out


def without_groups(x, rng):
    """The silhouette of k-means on normal data with the same correlations. A higher real value means real groups."""
    out = {}
    for k in KS:
        scores = []
        for _ in range(PAIRS):
            fake = rng.multivariate_normal(x.mean(axis=0), np.cov(x.T), size=len(x))
            scores.append(silhouette_score(fake, groups('k-means', k, fake)[0]))
        out[k] = {'mean': round(float(np.mean(scores)), 3), 'highest': round(float(np.max(scores)), 3)}
    return out


def dbscan(x):
    out = []
    for eps in (0.8, 1.0, 1.2, 1.5, 1.8):
        labels = DBSCAN(eps=eps, min_samples=16).fit_predict(x)
        sizes = np.bincount(labels[labels >= 0]).tolist() if (labels >= 0).any() else []
        out.append({'eps': eps, 'groups': len(sizes), 'sizes': sizes, 'noise': round(float((labels < 0).mean()), 3)})
    return out


def choose_k(results):
    rows = [r for r in results if r['method'] == 'k-means' and r['k'] >= FEWEST_ROLES and r['rand_halves'] >= STABLE]
    return max(rows, key=lambda r: r['silhouette'])['k'] if rows else None


class Roles:
    """The k-means roles learned from the profiles of the seasons before 1 season."""

    def __init__(self, profiles, season, k):
        fit = profiles[profiles.season_start.between(season-FIT_SEASONS, season-1)]
        self.scaler = StandardScaler().fit(fit[FEATURES].to_numpy())
        self.model = KMeans(k, n_init=10, random_state=SEED).fit(self.z(fit))

    def z(self, frame):
        return self.scaler.transform(frame[FEATURES].to_numpy())


def between_seasons(profiles, k):
    """For each season: do 2 fits 1 season apart agree, and how many players keep their role in the next season?"""
    out = []
    for season in range(FIRST_SEASON+2, profiles.season_start.max()+1):
        now, old = Roles(profiles, season, k), Roles(profiles, season-1, k)
        rows = profiles[profiles.season_start == season]
        labels = now.model.predict(now.z(rows))
        before = profiles[profiles.season_start == season-1]
        pairs = pd.Series(labels, rows.player_id).to_frame('now').join(
            pd.Series(now.model.predict(now.z(before)), before.player_id).rename('before'), how='inner')
        out.append({'season': season, 'rand_of_2_fits': round(adjusted_rand_score(labels, old.model.predict(old.z(rows))), 3),
                    'players': len(pairs), 'kept_role': round(float((pairs.now == pairs.before).mean()), 3),
                    'kept_by_chance': round(float((pairs.now.value_counts(normalize=True)*pairs.before.value_counts(
                        normalize=True)).sum()), 3)})
    return out


def earlier_state(rows, flags):
    """Add what is known before each game: the totals of this season and of the last one, the usual minutes, the position."""
    names = list(TOTALS.values())
    season = rows.groupby(['player_id', 'season_start'])
    before = season[names].cumsum()-rows[names]
    last = rows.groupby(['player_id', 'season_start'])[names].sum().reset_index()
    last['season_start'] += 1
    previous = rows[['player_id', 'season_start']].merge(last, how='left', on=['player_id', 'season_start'])[names]
    known = (before+previous.fillna(0).to_numpy()).add_prefix('known_')
    out = pd.concat([rows, known], axis=1)
    out['earlier'] = season.cumcount()
    out['usual'] = season['min'].transform(lambda m: m.shift(1).rolling(RECENT_GAMES, min_periods=1).mean())
    # The state after the game, for a player who misses the next one.
    after = (known.to_numpy()+rows[names].to_numpy())
    out[[f'after_{name}' for name in names]] = after
    out['usual_after'] = season['min'].transform(lambda m: m.rolling(RECENT_GAMES, min_periods=1).mean())
    current = pd.DataFrame({position: rows.starting_position.eq(position).astype(int) for position in POSITIONS})
    starts = current.groupby(rows.player_id).cumsum()
    flag = rows.player_id.map(flags).fillna('F').to_numpy()
    for name, counts in (('position', starts-current), ('position_after', starts)):
        values = counts.to_numpy()
        out[name] = np.where(values.sum(axis=1) > 0, np.array(POSITIONS)[values.argmax(axis=1)], flag)
    return out


def missing_games(state):
    """Return 1 row for each player with many usual minutes who misses a game right after a game that he played."""
    games = state[['team_id', 'season_start', 'day', 'game_id']].drop_duplicates()
    games = games.sort_values(['team_id', 'day'])
    games['next_game'] = games.groupby(['team_id', 'season_start']).game_id.shift(-1)
    rows = state.merge(games[['team_id', 'game_id', 'next_game']], on=['team_id', 'game_id'])
    rows = rows[(rows.usual_after >= MISSING_MINUTES) & (rows.earlier+1 >= EARLIER_GAMES) & rows.next_game.notna()]
    played = set(zip(state.player_id, state.game_id))
    kept = [(player, game) not in played for player, game in zip(rows.player_id, rows.next_game)]
    return rows[kept]


def label(frame, prefix, position, roles):
    """Add the learned role, the fixed role and the z profile of each row, from the totals with this prefix."""
    totals = frame[[f'{prefix}_{name}' for name in TOTALS.values()]].set_axis(list(TOTALS.values()), axis=1)
    profile = rates(totals)
    z = roles.z(profile)
    points = 36*totals.pts/totals['min']
    return pd.DataFrame({'learned': roles.model.predict(z), 'position': frame[position].to_numpy(),
                         'fixed': fixed_role(points, profile.rebounds, profile.assists, frame[position])}), z


def replacement_rows(state, missing, profiles, k, seasons):
    """Return 1 row for each teammate who plays a game that a usual player misses.

    gain: his minutes minus his usual minutes. missing: the usual minutes of the missing players.
    same_x: the part of these minutes from missing players with the same position or role.
    close: the same minutes, weighted by how near the 2 profiles are.
    """
    out = []
    for season in seasons:
        roles = Roles(profiles, season, k)
        out_players = missing[(missing.season_start == season) & (missing.after_min >= ROLE_MINUTES)].reset_index(drop=True)
        mates = state[(state.season_start == season) & (state.earlier >= EARLIER_GAMES)
                      & (state.known_min >= ROLE_MINUTES)
                      & state.game_id.isin(out_players.next_game)].reset_index(drop=True)
        out_labels, out_z = label(out_players, 'after', 'position_after', roles)
        mate_labels, mate_z = label(mates, 'known', 'position', roles)
        pairs = mates[['game_id', 'team_id']].assign(mate=range(len(mates))).merge(
            out_players[['next_game', 'team_id', 'usual_after']].assign(absent=range(len(out_players))),
            left_on=['game_id', 'team_id'], right_on=['next_game', 'team_id'])
        minutes = pairs.usual_after.to_numpy()
        table = {'missing': minutes}
        for name in ('position', 'fixed', 'learned'):
            same = mate_labels[name].to_numpy()[pairs.mate] == out_labels[name].to_numpy()[pairs.absent]
            table[f'same_{name}'] = minutes*same
        distance = ((mate_z[pairs.mate]-out_z[pairs.absent])**2).mean(axis=1)
        table['close'] = minutes*np.exp(-distance)
        summed = pd.DataFrame(table).groupby(pairs.mate.to_numpy()).sum()
        rows = mates.loc[summed.index, ['season_start', 'day', 'game_id', 'team_id', 'player_id', 'usual', 'min']]
        out.append(pd.concat([rows, summed], axis=1).assign(gain=rows['min']-rows.usual))
    return pd.concat(out, ignore_index=True)


SETS = {'minutes only': [], 'position': ['same_position'], 'fixed role': ['same_fixed'],
        'learned role': ['same_learned'], 'near profile': ['close'],
        'position and fixed role': ['same_position', 'same_fixed'],
        'position and learned role': ['same_position', 'same_learned'],
        'position and near profile': ['same_position', 'close']}


def design(rows, columns):
    parts = [np.ones(len(rows)), rows.usual, rows.usual**2, rows.missing, rows.missing*rows.usual]
    for column in columns:
        parts += [rows[column], rows[column]*rows.usual]
    return np.column_stack(parts)


def score_sets(rows, seasons, first):
    """Fit each set on the earlier seasons and score the next one. Return the absolute error of each row for each set."""
    scored = []
    for season in seasons:
        train = rows[rows.season_start.between(first, season-1)]
        test = rows[rows.season_start == season].copy()
        for name, columns in SETS.items():
            weights = np.linalg.lstsq(design(train, columns), train.gain, rcond=None)[0]
            test[name] = design(test, columns) @ weights
        scored.append(test)
    return pd.concat(scored, ignore_index=True)


def day_interval(values, days, rng):
    """Return the mean and its 95% interval, with a bootstrap by game day."""
    sums = pd.DataFrame({'sum': np.asarray(values, float), 'count': 1}).groupby(np.asarray(days)).sum().to_numpy()
    picks = rng.integers(len(sums), size=(DRAWS, len(sums)))
    draws = sums[picks].sum(axis=1)
    low, high = np.quantile(draws[:, 0]/draws[:, 1], [0.025, 0.975])
    return {'mean': round(float(np.mean(values)), 4), 'low': round(float(low), 4), 'high': round(float(high), 4)}


def summary(scored, rng):
    errors = {name: (scored.gain-scored[name]).abs() for name in SETS}
    # In each game: the teammate that the model ranks first. Did he gain the most minutes?
    team_games = scored.groupby(['game_id', 'team_id'])
    best = scored.loc[team_games.gain.idxmax()].set_index(['game_id', 'team_id'])
    out = {'rows': len(scored), 'games': int(team_games.ngroups), 'game_days': int(scored.day.nunique()), 'sets': {}}
    hits = {}
    for name in SETS:
        first = scored.loc[team_games[name].idxmax()].set_index(['game_id', 'team_id'])
        hits[name] = (first.player_id == best.player_id).astype(float)
        out['sets'][name] = {'mae_minutes': round(float(errors[name].mean()), 4),
                             'first_pick_right': round(float(hits[name].mean()), 4)}
    pairs = [('learned role', 'position'), ('learned role', 'fixed role'), ('position', 'minutes only'),
             ('position and learned role', 'position'), ('position and fixed role', 'position'),
             ('position and near profile', 'position'), ('position and learned role', 'position and fixed role')]
    # Above 0: the first set is better.
    out['gains'] = {f'{a} against {b}': {
        'mae_minutes': day_interval(errors[b]-errors[a], scored.day, rng),
        'first_pick_right': day_interval(hits[a]-hits[b], best.day, rng)} for a, b in pairs}
    out['extra_minutes'] = {}
    for name in ('position', 'fixed', 'learned'):
        same = scored[f'same_{name}'] > 0
        out['extra_minutes'][name] = {'same': round(float(scored.gain[same].mean()), 2),
                                      'other': round(float(scored.gain[~same].mean()), 2),
                                      'share_same': round(float(same.mean()), 3)}
    return out


def describe(profiles, k, positions):
    """The roles that the test season uses: centres, sizes, examples, the map and the comparison with the fixed rules."""
    roles = Roles(profiles, LAST_SEASON+1, k)
    fit = profiles[profiles.season_start.between(LAST_SEASON+1-FIT_SEASONS, LAST_SEASON)].reset_index(drop=True)
    z = roles.z(fit)
    labels = roles.model.predict(z)
    distance = roles.model.transform(z)
    position = fit.player_id.map(positions)
    fixed = fixed_role(fit.points, fit.rebounds, fit.assists, position)
    pca = PCA(2).fit(z)
    last = fit.season_start == LAST_SEASON
    centres = []
    for group in range(k):
        members = labels == group
        near = fit[last & members].assign(d=distance[last & members, group]).nsmallest(6, 'd')
        centres.append({'group': group, 'share': round(float(members.mean()), 3),
                        'centre': {**fit.loc[members, FEATURES].mean().round(2).to_dict(),
                                   'points': round(float(fit.points[members].mean()), 1)},
                        'centre_z': dict(zip(FEATURES, roles.model.cluster_centers_[group].round(2).tolist())),
                        'nearest_players': near.name.tolist()})
    return {'groups': centres,
            'pca': {'variance_explained': pca.explained_variance_ratio_.round(3).tolist(),
                    'axes': [dict(zip(FEATURES, axis.round(2).tolist())) for axis in pca.components_]},
            'rand_with_fixed_rules': round(float(adjusted_rand_score(fixed, labels)), 3),
            'rand_with_position': round(float(adjusted_rand_score(position, labels)), 3),
            'fixed_rules_silhouette': round(float(silhouette_score(z, fixed)), 3),
            'position_silhouette': round(float(silhouette_score(z, position)), 3),
            'learned_silhouette': round(float(silhouette_score(z, labels)), 3),
            'fixed_by_learned': pd.crosstab(pd.Series(fixed), pd.Series(labels)).to_dict()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('output', type=Path)
    parser.add_argument('--data', type=Path, default=Path('data/processed'))
    parser.add_argument('--test', action='store_true', help='Score the test season, once, after every choice.')
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f'{args.output} exists. Choose a new folder.')
    rng = np.random.default_rng(SEED)
    rows = load(args.data, TEST_SEASON if args.test else LAST_SEASON)
    players = read_table(args.data, 'players', ['player_id', 'guard', 'forward', 'center']).set_index('player_id')
    flags = players[['guard', 'forward', 'center']].fillna(0).idxmax(axis=1).map(
        {'guard': 'G', 'forward': 'F', 'center': 'C'}).to_dict()
    # The test season never enters a fit of the roles.
    profiles = season_profiles(rows[rows.season_start <= LAST_SEASON])
    fit = profiles[profiles.season_start > LAST_SEASON-FIT_SEASONS]
    raw = fit[FEATURES].to_numpy()
    x = StandardScaler().fit_transform(raw)
    methods = compare_methods(x, rng)
    k = choose_k(methods)
    result = {'seed': SEED, 'profiles': len(fit), 'fit_seasons': [LAST_SEASON+1-FIT_SEASONS, LAST_SEASON],
              'methods': methods, 'scaling': compare_scaling(raw), 'dbscan': dbscan(x),
              'silhouette_of_data_without_groups': without_groups(x, rng), 'chosen_k': k}
    if k is None:
        print(json.dumps(result, indent=1))
        raise SystemExit('No K is stable enough.')
    state = earlier_state(rows, flags)
    known = state[state.season_start <= LAST_SEASON]
    result['roles'] = describe(profiles, k, known.groupby('player_id').position_after.last())
    result['between_seasons'] = between_seasons(profiles, k)
    missing = missing_games(state)
    first = FIRST_SEASON+1
    table = replacement_rows(state, missing, profiles, k, range(first, (TEST_SEASON if args.test else LAST_SEASON)+1))
    result['replacement'] = {'rolling_seasons': summary(score_sets(table, range(first+2, LAST_SEASON+1), first), rng)}
    # Another K, to see how much the answer depends on it. It never changes the choice.
    result['replacement']['other_k'] = {}
    for other in (4, 5):
        rolling = replacement_rows(state, missing, profiles, other, range(first, LAST_SEASON+1))
        result['replacement']['other_k'][other] = summary(
            score_sets(rolling, range(first+2, LAST_SEASON+1), first), rng)['gains']['position and learned role against position']
    if args.test:
        result['replacement']['test_season'] = summary(score_sets(table, [TEST_SEASON], first), rng)
    args.output.mkdir(parents=True)
    (args.output/'metrics.json').write_text(json.dumps(result, indent=1)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
