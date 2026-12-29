from ev import *
import json, lightgbm as lgb
S = json.load(open(W+'sets.json'))
R1 = ev(['elo', 'margin10', 'rest', 'b2b', 'neutral'])
res = {k: ev(v) for k, v in S.items()}
name = min(res, key=lambda k: res[k]['mean']); F = S[name]; RF = res[name]
out = [f'FINAL SET = {name} n={len(F)} mean={RF["mean"]:.4f} C={RF["C"]}', str(F), 'final | '+fmt(RF)]
print('\n'.join(out), flush=True)
def say(s): out.append(s); print(s, flush=True)

say('--- g7 training window')
g7 = {}
for start in (2010, 2015, 2019):
    for hl in (None, 1, 2, 4):
        r = ev(F, start=start, hl=hl); g7[(start, hl)] = r
        say(f'| start {start} hl {hl} | {fmt(r)} |')
start, hl = min(g7, key=lambda k: g7[k]['mean'])
if g7[(2010, None)]['mean'] - g7[(start, hl)]['mean'] < 0.0005:
    start, hl = 2010, None
RB = g7[(start, hl)]
say(f'chosen window start={start} hl={hl} (switch only if gain >= 0.0005)')

say('--- g8 lightgbm and blend')
def gbm(d, val, par, n):
    tr = d[(d.season < val) & (d.season >= start)]; va = d[d.season == val]
    w = .5**((val-1-tr.season.values)/hl) if hl else None
    m = lgb.train(dict(objective='binary', verbose=-1, seed=0, num_threads=1, **par),
                  lgb.Dataset(mat(tr, F), tr.y.values, weight=w), n)
    return m.predict(mat(va, F))
best = None
for leaves, mindata in ((4, 200), (8, 200), (15, 400)):
    for n in (150, 300, 600):
        par = dict(num_leaves=leaves, min_data_in_leaf=mindata, learning_rate=.01, lambda_l2=5.0, feature_fraction=.8, bagging_fraction=.8, bagging_freq=1)
        ps = [gbm(dev, v, par, n) for v in FOLDS]
        ms = [metrics(dev[dev.season == v].y.values, p) for v, p in zip(FOLDS, ps)]
        mean = (ms[0][0]+ms[1][0])/2
        if best is None or mean < best['mean']: best = dict(mean=mean, m=ms, p=ps, C=f'leaves{leaves} n{n}', par=par, n=n)
say('| lightgbm | '+fmt(best)+' |')
bl = None
for a in (.25, .5, .75):
    ps = [(1-a)*x+a*y for x, y in zip(RB['p'], best['p'])]
    ms = [metrics(dev[dev.season == v].y.values, p) for v, p in zip(FOLDS, ps)]
    r = dict(mean=(ms[0][0]+ms[1][0])/2, m=ms, p=ps, C=f'lgb weight {a}')
    say('| blend | '+fmt(r)+' |')
for n_, r in (('final LR vs B1', RF), ('lgb vs final LR', best)):
    d, lo, hi = boot(R1 if 'B1' in n_ else RF, r); say(f'BOOT {n_} {d:+.4f} [{lo:+.4f},{hi:+.4f}]')

say('--- ablation of final set by family (val delta when removed; positive = family helps)')
fam = {'elo/form': lambda c: c in ('margin10', 'rest', 'b2b', 'neutral'),
       'roster strength': lambda c: c.split('_')[0] in ('av', 'full', 'share', 'wm'),
       'injury': lambda c: c.startswith(('n_', 'inj_', 'miss_')),
       'team eff': lambda c: c.startswith(('ew_', 'r10_', 'sea_', 'adj', 'net', 'mar1', 'mar2', 'mar4', 'mar5')) and c != 'margin10',
       'style/luck': lambda c: c.startswith('sty') or c in ('close_wp', 'winpct'),
       'priors': lambda c: c.startswith(('prior', 'cont', 'newshare', 'age', 'rookie')),
       'schedule': lambda c: c in ('g_last4', 'g_last7', 'three_in4', 'four_in6', 'travel', 'travel7', 'tzshift', 'tzabs', 'road_trip', 'alt_visit')}
for k, f in fam.items():
    cols = [c for c in F if not f(c)]
    if len(cols) < len(F):
        r = ev(cols); d, lo, hi = boot(RF, r); say(f'without {k} ({len(F)-len(cols)} cols): {d:+.4f} [{lo:+.4f},{hi:+.4f}]')

say('--- test 2025, scored once, train <=2024 (previously inspected by the team)')
def test(cols, C, s=2010, h=None):
    return metrics(df[df.season == 2025].y.values, fit_pred(cols, df, 2025, C, s, h))
for n_, m in (('elo', test(['elo'], ev(['elo'])['C'])), ('B1', test(['elo', 'margin10', 'rest', 'b2b', 'neutral'], R1['C'])),
              ('final', test(F, RB['C'], start, hl))):
    say(f'TEST {n_} logloss {m[0]:.4f} acc {m[1]:.3f} brier {m[2]:.4f}')
open(W+'final.txt', 'w').write('\n'.join(out))
