import pandas as pd, numpy as np, json
from sklearn.linear_model import Ridge
d=pd.read_parquet('feats.parquet'); F=json.load(open('groups.json'))
T=['pts','reb','ast','stl','blk','tov','tpm','min']
G=['base','p1','p2','p3','p4','p5','p6']
ALL=[c for g in G for c in F[g]]
BL={t:f'{t}_l10' for t in T[:-2]}; BL.update(tpm='tpm_l10',min='min_l10b')
def split(val,start=2019,train_end=None):
    return d[(d.season>=start)&(d.season<(train_end or val))], d[d.season==val]
def prep(tr,te,cols):
    a=tr[cols].to_numpy('float64',copy=True); b=te[cols].to_numpy('float64',copy=True)
    a[~np.isfinite(a)]=np.nan; b[~np.isfinite(b)]=np.nan
    mu=np.nanmean(a,0); mu=np.nan_to_num(mu)
    a=np.where(np.isnan(a),mu,a); b=np.where(np.isnan(b),mu,b)
    s=a.std(0); s[s==0]=1
    return (a-mu)/s,(b-mu)/s
def ridge(tr,te,cols,targets=T,alpha=1.0,w=None,Y=None):
    a,b=prep(tr,te,cols)
    m=Ridge(alpha=alpha).fit(a,tr[targets].to_numpy() if Y is None else Y,sample_weight=w)
    return m.predict(b)
def mae(te,P,targets=T):
    return pd.Series(np.abs(te[targets].to_numpy()-P).mean(0),index=targets)
