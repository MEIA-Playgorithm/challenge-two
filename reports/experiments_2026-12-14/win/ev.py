import pandas as pd, numpy as np, warnings
from sklearn.linear_model import LogisticRegression
warnings.filterwarnings('ignore')
W = '/tmp/claude-1000/s/192194498141/scratchpad/exp/win/'
df = pd.read_parquet(W + 'feat.parquet')
dev = df[df.season <= 2024].reset_index(drop=True)   # 2025 is never touched here
CS = [.001, .003, .01, .03, .1, .3, 1.0]
FOLDS = (2023, 2024)

def mat(d, cols):
    return np.column_stack([d['h_'+c].values - d['a_'+c].values if 'h_'+c in d else d[c].values for c in cols]).astype(float)

def prep(Xtr, Xv):
    med = np.nanmedian(Xtr, 0); med = np.nan_to_num(med)
    Xtr = np.where(np.isnan(Xtr), med, Xtr); Xv = np.where(np.isnan(Xv), med, Xv)
    mu = Xtr.mean(0); sd = Xtr.std(0); sd[sd == 0] = 1
    return (Xtr-mu)/sd, (Xv-mu)/sd

def fit_pred(cols, d, val, C, start=2010, hl=None):
    tr = d[(d.season < val) & (d.season >= start)]; va = d[d.season == val]
    Xtr, Xv = prep(mat(tr, cols), mat(va, cols))
    w = .5**((val-1-tr.season.values)/hl) if hl else None
    m = LogisticRegression(C=C, max_iter=2000).fit(Xtr, tr.y.values, sample_weight=w)
    return m.predict_proba(Xv)[:, 1]

def metrics(y, p):
    p = np.clip(p, 1e-6, 1-1e-6)
    return (-np.mean(y*np.log(p)+(1-y)*np.log(1-p)), np.mean((p > .5) == y), np.mean((p-y)**2))

def ev(cols, start=2010, hl=None, cs=CS):
    best = None
    for C in cs:
        ps = [fit_pred(cols, dev, v, C, start, hl) for v in FOLDS]
        ms = [metrics(dev[dev.season == v].y.values, p) for v, p in zip(FOLDS, ps)]
        mean = (ms[0][0]+ms[1][0])/2
        if best is None or mean < best['mean']:
            best = dict(mean=mean, C=C, m=ms, p=ps)
    return best

def fmt(r):
    return ' | '.join(f'{m[0]:.4f} | {m[1]:.3f} | {m[2]:.4f}' for m in r['m']) + f' | {r["mean"]:.4f} | {r["C"]}'

def boot(a, b, n=4000):
    """day-block paired bootstrap of logloss(b) - logloss(a), pooled folds"""
    d = dev[dev.season.isin(FOLDS)]
    y = d.y.values
    def ll(r):
        p = np.clip(np.concatenate(r['p']), 1e-6, 1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p))
    diff = ll(b)-ll(a)
    s = pd.Series(diff).groupby(d.day.values).agg(['sum', 'size'])
    rng = np.random.default_rng(0)
    idx = rng.integers(0, len(s), (n, len(s)))
    v = s['sum'].values[idx].sum(1)/s['size'].values[idx].sum(1)
    return diff.mean(), np.percentile(v, 2.5), np.percentile(v, 97.5)
