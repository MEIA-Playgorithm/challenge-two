from common import *
import lightgbm as lgb,time
tr,te=split(2023)
for th in (2,4,8):
    t=time.time(); lgb.train(dict(objective='mae',learning_rate=0.08,num_threads=th,max_bin=63,min_child_samples=200,feature_fraction=0.6,verbose=-1,force_col_wise=True),lgb.Dataset(tr[ALL],tr.pts),100); print(th,time.time()-t,flush=True)
