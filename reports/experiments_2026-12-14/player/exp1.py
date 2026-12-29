from common import *
res={}
# reproduction
for name,end in [('train2019-23',2024),('train2019-24',2025)]:
    tr,te=split(2025,train_end=end)
    print('repro',name,mae(te,ridge(tr,te,F['base'],T[:3]),T[:3]).round(4).to_dict(),'last10',mae(te,te[[BL[t] for t in T[:3]]].to_numpy(),T[:3]).round(4).to_dict(),len(tr),len(te))
for val in (2023,2024):
    tr,te=split(val)
    res[(val,'last10')]=mae(te,te[[BL[t] for t in T]].to_numpy())
    res[(val,'base')]=mae(te,ridge(tr,te,F['base']))
    cum=list(F['base'])
    for g in G[1:]:
        res[(val,'base+'+g)]=mae(te,ridge(tr,te,F['base']+F[g]))
        cum+=F[g]; res[(val,'cum_'+g)]=mae(te,ridge(tr,te,cum))
    for g in G[1:]:
        res[(val,'all-'+g)]=mae(te,ridge(tr,te,[c for c in ALL if c not in F[g]]))
    for a in (10,100,1000):
        res[(val,f'all_a{a}')]=mae(te,ridge(tr,te,ALL,alpha=a))
r=pd.DataFrame(res).T
m=r.groupby(level=1,sort=False).mean()
r.to_csv('ridge_folds.csv')
pd.set_option('display.width',200)
print(r.loc[2023].round(4)); print(r.loc[2024].round(4)); print('mean delta vs base'); print((m-m.loc['base']).round(4).to_string())
