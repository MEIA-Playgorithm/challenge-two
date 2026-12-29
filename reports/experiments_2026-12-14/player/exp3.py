from common import *
rows={}
for val in (2023,2024):
    tr,te=split(val)
    rows[(val,'all')]=mae(te,ridge(tr,te,ALL,alpha=1000))
    for g in G[1:]:
        rows[(val,'-'+g)]=mae(te,ridge(tr,te,[c for c in ALL if c not in F[g]],alpha=1000))
    for s in (2015,2010):
        rows[(val,f'from{s}')]=mae(te,ridge(split(val,start=s)[0],te,ALL,alpha=1000))
    R=ridge(tr,te,ALL,alpha=1000)
    rate=tr[T[:-1]].to_numpy()/tr[['min']].to_numpy()
    rows[(val,'two_stage')]=mae(te,ridge(tr,te,ALL,T[:-1],alpha=1000,w=tr['min'].to_numpy(),Y=rate)*R[:,[7]],T[:-1])
r=pd.DataFrame(rows).T; r.to_csv('ridge_a1000.csv')
m=r.groupby(level=1,sort=False).mean(); print((m-m.loc['all']).round(4).to_string()); print(m.loc['all'].round(4).to_dict())
