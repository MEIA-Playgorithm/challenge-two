from common import *
import lightgbm as lgb, sys, time
from sklearn.linear_model import PoissonRegressor
LP=dict(learning_rate=0.03,num_leaves=31,min_child_samples=200,feature_fraction=0.7,bagging_fraction=0.8,bagging_freq=1,lambda_l2=5,verbose=-1,num_threads=8,seed=42)
def gbm(tr,te,y,obj,cols=ALL,rounds=600,w=None,**kw):
    b=lgb.train(dict(LP,objective=obj,**kw),lgb.Dataset(tr[cols],y,weight=w),rounds)
    return b.predict(te[cols])
def out(*a): print(*a,flush=True)
preds={}; rows=[]
t0=time.time()
def rec(val,name,P,te,targets=T):
    for i,t in enumerate(targets):
        preds[(val,name,t)]=P[:,i]; rows.append((val,name,t,np.abs(te[t]-P[:,i]).mean(),np.sqrt(((te[t]-P[:,i])**2).mean()),(P[:,i]-te[t]).mean()))
    pd.DataFrame(rows,columns='val model target mae rmse bias'.split()).to_csv('models.csv',index=False)
    out(val,name,round(time.time()-t0),'s', {t:round(float(np.abs(te[t]-P[:,i]).mean()),4) for i,t in enumerate(targets)})
for val in (2023,2024):
    tr,te=split(val)
    R=ridge(tr,te,ALL,alpha=100); rec(val,'ridge_all',R,te)
    # two-stage: minutes x per-minute rate weighted by minutes
    rate=tr[T[:-1]].to_numpy()/tr[['min']].to_numpy()
    Rr=ridge(tr,te,ALL,T[:-1],alpha=100,w=tr['min'].to_numpy(),Y=rate)
    rec(val,'two_ridge',Rr*R[:,[7]],te,T[:-1])
    a,b=prep(tr,te,ALL)
    rec(val,'poisson_glm',np.column_stack([PoissonRegressor(alpha=0.01,max_iter=300).fit(a,tr[t].clip(lower=0)).predict(b) for t in T]),te)
    for name,obj in [('lgb_l2','regression'),('lgb_l1','mae')]:
        rec(val,name,np.column_stack([gbm(tr,te,tr[t],obj) for t in T]),te)
    mn=preds[(val,'lgb_l1','min')]
    P=np.column_stack([gbm(tr,te,tr[t]/tr['min'],'regression',w=tr['min'],rounds=400)*preds[(val,'lgb_l2','min')] for t in T[:-1]])
    rec(val,'two_lgb',P,te,T[:-1])
    for s in (2015,2010):
        tr2,_=split(val,start=s)
        rec(val,f'ridge_from{s}',ridge(tr2,te,ALL,alpha=100),te)
        rec(val,f'lgb_l1_from{s}',np.column_stack([gbm(tr2,te,tr2[t],'mae') for t in T]),te)
    np.save(f'preds_{val}.npy',{k[1:]:v for k,v in preds.items() if k[0]==val},allow_pickle=True)
out('done')
