from common import *
import lightgbm as lgb,time
def intervals(cp,cy,tp,ty):
    e=np.quantile(cp,np.linspace(0,1,11))[1:-1]; cb=np.searchsorted(e,cp); tb=np.searchsorted(e,tp)
    lo=np.array([np.quantile((cy-cp)[cb==k],.1) for k in range(10)]); hi=np.array([np.quantile((cy-cp)[cb==k],.9) for k in range(10)])
    L=np.maximum(tp+lo[tb],0); H=tp+hi[tb]
    return ((ty>=L)&(ty<=H)).mean(),(H-L).mean()
def fit_all(val):
    tr,te=split(val); return te,ridge(tr,te,ALL,alpha=1000)
(e23,P23),(e24,P24),(e25,P25)=[fit_all(v) for v in (2023,2024,2025)]
rows=[]
for i,t in enumerate(T):
    c24=intervals(P23[:,i],e23[t].to_numpy(),P24[:,i],e24[t].to_numpy()); c25=intervals(P24[:,i],e24[t].to_numpy(),P25[:,i],e25[t].to_numpy())
    rows.append((t,c24[0],c24[1],c25[0],c25[1]))
cov=pd.DataFrame(rows,columns='target cov2024 width2024 cov2025 width2025'.split()).round(3); cov.to_csv('coverage.csv',index=False); print(cov.to_string(index=False),flush=True)
tr,te=split(2025)
app=ridge(tr,te,F['base'])
def score(P,targets=T): 
    E=te[targets].to_numpy()-P
    return np.abs(E).mean(0),np.sqrt((E**2).mean(0)),-E.mean(0)
out={}
for n,P in [('last10',te[[BL[t] for t in T]].to_numpy()),('app17',app),('ridge_all',P25)]:
    a,r,b=score(P); out[n+'_mae']=a; out[n+'_rmse']=r; out[n+'_bias']=b
res=pd.DataFrame(out,index=T).round(4); res.to_csv('test2025.csv'); print(res.T.to_string(),flush=True)
LP=dict(objective='mae',learning_rate=0.08,num_leaves=31,min_child_samples=200,feature_fraction=0.6,max_bin=63,lambda_l2=5,num_threads=4,verbose=-1,seed=42,force_col_wise=True)
t0=time.time(); l1=[]
for t in ['pts','min','reb','ast','blk','stl']:
    if time.time()-t0>170: break
    a,b=split(2024); m=np.abs(b[t]-lgb.train(LP,lgb.Dataset(a[ALL],a[t]),150).predict(b[ALL])).mean()
    ridge_b=np.abs(e24[t].to_numpy()-P24[:,T.index(t)]).mean()
    line=dict(target=t,foldB_l1=m,foldB_ridge=ridge_b)
    if m<ridge_b:
        P=lgb.train(LP,lgb.Dataset(tr[ALL],tr[t]),150).predict(te[ALL])
        E=te[t].to_numpy()-P; line.update(test_l1=np.abs(E).mean(),test_rmse=np.sqrt((E**2).mean()),test_bias=-E.mean())
    l1.append(line); pd.DataFrame(l1).to_csv('l1.csv',index=False); print(line,round(time.time()-t0),flush=True)
print('done')
