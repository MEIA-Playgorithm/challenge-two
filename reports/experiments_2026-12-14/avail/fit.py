from common import *
from collections import defaultdict
import re, warnings, sys
warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.metrics import log_loss, roc_auc_score, brier_score_loss, accuracy_score
import lightgbm as lgb
import re
RANK={'Available':1,'Probable':2,'Questionable':3,'Doubtful':4,'Out':5}
CUTS=['mid','t90','t60']
BODY={'ankle':'ankle','knee':'knee','hamstring':'hamstring','calf':'calf|achilles','foot':'foot|toe|plantar','back':'back|lumbar','shoulder':'shoulder|clavic','hand':'hand|wrist|finger|thumb|elbow','hip':'hip|groin|adductor|quad|thigh','head':'concussion|head|face|nose|eye'}
REASON={'gleague':'g league|two-way|on assignment','injury':'injury/illness','illness':'illness|health and safety|covid|protocol','rest':r'\brest\b','personal':'personal|not with team|trade','suspension':'suspension','recond':'reconditioning|injury management|recovery|maintenance','surgery':'surgery|rehab|fracture|tear|torn','coach':'coach'}
rx={**{'rs_'+k:re.compile(v) for k,v in REASON.items()},**{'bp_'+k:re.compile(v) for k,v in BODY.items()}}
D=pd.read_parquet('features.parquet')
APP=['played_share_last5','played_share_last10','played_previous','missed_streak','days_since_last_played','minutes_last10','season_listed_games','team_back_to_back','home']
TG=[c for c in D if c.startswith('tg_')]
def groups(n):
    return {'status':[f'{n}_st_{k}' for k in RANK]+[f'{n}_noreport',f'{n}_nlisted_out'],
     'change':[f'{n}_d_prevgame',f'{n}_d_morning',f'{n}_prevfield',f'{n}_prevgame_rank'],
     'reason':[f'{n}_{k}' for k in rx],
     'days':[f'{n}_{k}' for k in ['streak','outstreak','days_on','prev_outstreak','prev_streak']],
     'age':['age'],'workload':['w_min7','w_games4','w_team4'],'position':['guard','forward','center','height'],
     'tank':['wp','owp','gp','tank','latewp'],'month':['month']}
def lr(): return make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),LogisticRegression(C=0.3,max_iter=600,tol=1e-3))
def gbm(): return lgb.LGBMClassifier(n_estimators=500,learning_rate=0.02,num_leaves=31,min_child_samples=200,subsample=0.8,subsample_freq=1,colsample_bytree=0.8,reg_lambda=5,verbose=-1,random_state=0,n_jobs=1)
def fit(model,cols,target,val,data):
    tr=data[data.season<val]; te=data[data.season==val]
    if target=='start': tr=tr[tr.season!=2021]
    m=model(); m.fit(tr[cols],tr[target]); pr=m.predict_proba(te[cols])[:,1]; y=te[target]
    return dict(ll=log_loss(y,pr),auc=roc_auc_score(y,pr),brier=brier_score_loss(y,pr),acc=accuracy_score(y,pr>.5),n=len(te),ntr=len(tr),base=y.mean()),m,pr
def cv(model,cols,target):
    a=fit(model,cols,target,2023,D)[0]; b=fit(model,cols,target,2024,D)[0]
    return dict(llA=a['ll'],llB=b['ll'],ll=(a['ll']+b['ll'])/2,auc=(a['auc']+b['auc'])/2,brier=(a['brier']+b['brier'])/2,nf=len(cols))
pd.set_option('display.width',200)
base=APP+TG
TARGETS=['played','p20','start']
for target in [sys.argv[1]]:
    cand={}
    cand['app9']=(lr,APP); cand['app9+teamgames']=(lr,base)
    for n in CUTS:
        G=groups(n)
        cand[f'{n}: app9+status']=(lr,APP+G['status'])
        cur=list(base)
        for k,v in G.items():
            cur=cur+v; cand[f'{n}: cum +{k}']=(lr,list(cur))
        cand[f'{n}: all lgbm']=(gbm,cur)
    n='t60'; G=groups(n); full=base+sum(G.values(),[])
    for k,v in G.items(): cand[f'drop {k} (t60)']=(lr,[c for c in full if c not in v])
    cand['drop teamgames (t60)']=(lr,[c for c in full if c not in TG])
    cand['drop app9 (t60)']=(lr,[c for c in full if c not in APP])
    for n in ['mid','t60']:
        G=groups(n); cand[f'{n}: app9+teamgames+status+reason+days']=(lr,base+G['status']+G['reason']+G['days'])
    cand['no report: all lgbm']=(gbm,base+['age','w_min7','w_games4','w_team4','guard','forward','center','height','wp','owp','gp','tank','latewp','month'])
    from joblib import Parallel,delayed
    res=pd.DataFrame(dict(zip(cand,Parallel(n_jobs=4)(delayed(cv)(m,c,target) for m,c in cand.values())))).T
    print('\n## VALIDATION target',target); print(res.round(4).to_string()); sys.stdout.flush()
    # test once: app9 baselines plus the selected model per cutoff and family
    sel=['app9','app9+teamgames','no report: all lgbm']
    for n in CUTS:
        for fam in (lr,gbm):
            ks=[k for k,(m,c) in cand.items() if k.startswith(n+':') and m is fam]
            sel.append(res.loc[ks].ll.astype(float).idxmin())
    tst={}
    for k in sel:
        s,m,pr=fit(*cand[k],target,2025,D); tst[k]=s
    print('\n## TEST 2025 target',target); print(pd.DataFrame(tst).T.astype(float).round(4).to_string())
    if target=='played':
        te=D[D.season==2025]
        for n in CUTS:
            k=res.loc[[k for k in cand if k.startswith(n+':')]].ll.astype(float).idxmin()
            s,m,pr=fit(*cand[k],target,2025,D); o=te[f'{n}_st_Out'].values==1
            print(n,k,'test ll on non-Out rows',log_loss(te.played[~o],pr[~o]).round(4),'auc',roc_auc_score(te.played[~o],pr[~o]).round(4),'n',(~o).sum(),'Out share',o.mean().round(3))
            q=pd.cut(pr,[0,.1,.3,.5,.7,.9,1]); print(pd.DataFrame(dict(q=q,pr=pr,y=te.played.values)).groupby('q',observed=True)[['pr','y']].mean().round(3).T.to_string())
