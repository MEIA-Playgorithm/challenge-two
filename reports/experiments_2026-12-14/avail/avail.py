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
g,p,i=load()
i=i[i.season.between(2018,2025)&i.current_status.notna()].dropna(subset=['game_id','person_id','team_id']).copy()
i['pid']=i.person_id.astype('int64'); i['tm']=i.team_id.astype(float).astype('int64')
i=i.merge(g[['gameId','tip','date']].rename(columns={'gameId':'game_id'}),on='game_id')
# snapshots per cutoff: latest report of that team for that game at or before the cutoff
CUTS={'mid':i.date,'t90':i.tip-pd.Timedelta(minutes=90),'t60':i.tip-pd.Timedelta(minutes=60)}
snap={}
for n,c in CUTS.items():
    y=i[i.dt<=c]; y=y[y.dt==y.groupby(['game_id','tm']).dt.transform('max')]
    y=y.drop_duplicates(['game_id','tm','pid'],keep='last')
    d=defaultdict(dict)
    for row in y[['game_id','tm','pid','current_status','reason','previous_status']].itertuples(index=False):
        d[(row[0],row[1])][row[2]]=(row[3],str(row[4]),str(row[5]))
    snap[n]=d
covered=set(k[0] for k in snap['t60'])
RANK={'Available':1,'Probable':2,'Questionable':3,'Doubtful':4,'Out':5}
BODY={'ankle':'ankle','knee':'knee','hamstring':'hamstring','calf':'calf|achilles','foot':'foot|toe|plantar','back':'back|lumbar','shoulder':'shoulder|clavic','hand':'hand|wrist|finger|thumb|elbow','hip':'hip|groin|adductor|quad|thigh','head':'concussion|head|face|nose|eye'}
REASON={'gleague':'g league|two-way|on assignment','injury':'injury/illness','illness':'illness|health and safety|covid|protocol','rest':r'\brest\b','personal':'personal|not with team|trade','suspension':'suspension','recond':'reconditioning|injury management|recovery|maintenance','surgery':'surgery|rehab|fracture|tear|torn','coach':'coach'}
rx={**{'rs_'+k:re.compile(v) for k,v in REASON.items()},**{'bp_'+k:re.compile(v) for k,v in BODY.items()}}
rcache={}
def rflags(s):
    if s not in rcache:
        t=s.lower().replace('return to competition','')+('reconditioning' if 'return to competition' in s.lower() else '')
        rcache[s]={k:int(bool(v.search(t))) for k,v in rx.items()}
    return rcache[s]
NOR={k:0 for k in rx}
pl=r('players').drop_duplicates('personId').set_index('personId')
birth=pd.to_datetime(pl.birthDate,errors='coerce').to_dict(); pos={k:(v.guard,v.forward,v.center,v.heightInches) for k,v in pl.iterrows()}
box={(a,b):(t,m,s) for a,b,t,m,s in zip(p.gameId,p.pid,p.team,p['min'],p.started)}
listed_box=defaultdict(list)
for a,b in box: listed_box[a].append(b)
g=g.sort_values(['date','gameId'])
# histories (only earlier days are visible: updated after each day)
H=defaultdict(lambda:dict(listed=[],pmin=[],last=None,lteam=None,miss=0,sc=defaultdict(int),pdates=[],pm=[],starts=[],inj=None,last_status={}))
T=defaultdict(lambda:dict(dates=[],games=[],w=defaultdict(int),n=defaultdict(int)))  # games: list of {pid:(min,started)}
rows=[]
for day,dg in g.groupby('date',sort=True):
    for gm in dg.itertuples():
        gid,season=gm.gameId,gm.season
        for team,opp,home in ((gm.hometeamId,gm.awayteamId,1),(gm.awayteamId,gm.hometeamId,0)):
            th=T[team]; o=T[opp]
            recent_games=[x for d,x in zip(th['dates'],th['games']) if (day-d).days<=30]
            if season<2018 or gid not in covered or not recent_games: continue
            rec={q for x in recent_games for q,v in x.items() if v[0]>0 and H[q]['lteam']==team}
            cand=rec|set(snap['mid'].get((gid,team),{}))
            b2b=int(bool(th['dates']) and (day-th['dates'][-1]).days==1)
            wp=th['w'][season]/th['n'][season] if th['n'][season] else .5
            owp=o['w'][season]/o['n'][season] if o['n'][season] else .5
            sg=th['games'][-10:]
            for q in cand:
                h=H[q]; act=box.get((gid,q))
                if act and act[0]!=team: act=None
                mins=act[1] if act else 0
                L=h['listed']; 
                f=dict(gid=gid,pid=q,team=team,season=season,date=day,played=int(mins>0),p20=int(mins>=20),start=int(bool(act and act[2])),recent=int(q in rec),
                 played_share_last5=np.mean(L[-5:]) if L else np.nan, played_share_last10=np.mean(L) if L else np.nan,
                 played_previous=L[-1] if L else np.nan, missed_streak=h['miss'],
                 days_since_last_played=min((day-h['last']).days,60) if h['last'] is not None else np.nan,
                 minutes_last10=np.mean(h['pmin']) if h['pmin'] else np.nan, season_listed_games=h['sc'][season], team_back_to_back=b2b, home=home)
                # team-game history (counts absences that have no box score row)
                v=[x.get(q,(0,0)) for x in sg]; pl_=[int(a>0) for a,_ in v]
                f.update(tg_share3=np.mean(pl_[-3:]),tg_share10=np.mean(pl_),tg_prev=pl_[-1],tg_min3=np.mean([a for a,_ in v[-3:]]),tg_min10=np.mean([a for a,_ in v]),
                    tg_p20_10=np.mean([a>=20 for a,_ in v]),tg_start5=np.mean([s for _,s in v[-5:]]),tg_start10=np.mean([s for _,s in v]),tg_startprev=v[-1][1],
                    tg_miss=next((k for k,a in enumerate(pl_[::-1]) if a),len(pl_)))
                b=birth.get(q); ps=pos.get(q,(np.nan,)*4)
                d7=[m for d,m in zip(h['pdates'],h['pm']) if (day-d).days<=7]
                f.update(age=(day-b).days/365.25 if pd.notna(b) else np.nan,
                    w_min7=sum(d7), w_games4=sum((day-d).days<=3 for d in h['pdates']), w_team4=sum((day-d).days<=3 for d in th['dates'][-5:]),
                    guard=ps[0],forward=ps[1],center=ps[2],height=ps[3],
                    wp=wp,owp=owp,gp=th['n'][season],tank=int(wp<.35 and th['n'][season]>=55),latewp=wp*max(th['n'][season]-50,0),month=(day.month-10)%12)
                for n in CUTS:
                    s=snap[n].get((gid,team))
                    e=s.get(q) if s else None
                    st=e[0] if e else None
                    for k in RANK: f[f'{n}_st_{k}']=int(st==k)
                    f[f'{n}_noreport']=int(s is None)
                    f[f'{n}_nlisted_out']=sum(x[0]=='Out' for x in s.values()) if s else 0
                    rank=RANK.get(st,0); prev=h['inj']  # prev = (team game index, {cut:(rank,streak,outstreak,since)})
                    pv=prev[1][n] if prev and prev[0]==len(th['games'])-1 and prev[2]==team else (0,0,0,None)
                    mr=snap['mid'].get((gid,team),{}).get(q); mr=RANK.get(mr[0],0) if mr else 0
                    pr=e[2].split()[0] if e else ''
                    f.update({f'{n}_d_prevgame':rank-pv[0],f'{n}_d_morning':rank-mr,f'{n}_prevfield':RANK.get(pr,0),
                        f'{n}_prevgame_rank':pv[0],f'{n}_streak':pv[1]+1 if e else 0,f'{n}_outstreak':pv[2]+1 if st=='Out' else 0,
                        f'{n}_days_on':(day-pv[3]).days if e and pv[3] is not None else (0 if e else -1),f'{n}_prev_outstreak':pv[2],f'{n}_prev_streak':pv[1]})
                    for k,val in (rflags(e[1]) if e else NOR).items(): f[f'{n}_{k}']=val
                rows.append(f)
    # update after the whole day
    for gm in dg.itertuples():
        for team,home in ((gm.hometeamId,1),(gm.awayteamId,0)):
            th=T[team]; idx=len(th['games']); game={}
            won=(gm.winner==team)
            # injury memory uses the report snapshot of that game
            for q in set().union(*[set(snap[n].get((gm.gameId,team),{})) for n in CUTS]):
                h=H[q]; prev=h['inj']; st={}
                for n in CUTS:
                    e=snap[n].get((gm.gameId,team),{}).get(q)
                    pv=prev[1][n] if prev and prev[0]==idx-1 and prev[2]==team else (0,0,0,None)
                    st[n]=(RANK[e[0]],pv[1]+1,pv[2]+1 if e[0]=='Out' else 0,pv[3] if pv[3] is not None else gm.date) if e and e[0] in RANK else (0,0,0,None)
                h['inj']=(idx,st,team)
            for q in listed_box[gm.gameId]:
                t,m,s=box[(gm.gameId,q)]
                if t!=team: continue
                game[q]=(m,s); h=H[q]; h['lteam']=team
                h['listed']=(h['listed']+[int(m>0)])[-10:]; h['sc'][gm.season]+=1
                if m>0:
                    h['pmin']=(h['pmin']+[m])[-10:]; h['last']=gm.date; h['miss']=0
                    h['pdates']=(h['pdates']+[gm.date])[-8:]; h['pm']=(h['pm']+[m])[-8:]
                else: h['miss']+=1
            th['dates'].append(gm.date); th['games'].append(game); th['w'][gm.season]+=int(won); th['n'][gm.season]+=1
D=pd.DataFrame(rows); D.to_parquet('features.parquet')
# coverage of the population
pp=p[p.gameId.isin(set(D.gid))&(p['min']>0)]
keys=set(zip(D.gid,D.pid)); tg=set(zip(D.gid,D.team))
m=[(a,b) in keys for a,b,t in zip(pp.gameId,pp.pid,pp.team) if (a,t) in tg]
print('population rows',len(D),'team-games',len(tg),'share of actual appearances covered',np.mean(m).round(4))
print(D.groupby('season')[['played','p20','start','recent']].mean().round(3).assign(n=D.groupby('season').size()))

APP=['played_share_last5','played_share_last10','played_previous','missed_streak','days_since_last_played','minutes_last10','season_listed_games','team_back_to_back','home']
TG=[c for c in D if c.startswith('tg_')]
def groups(n):
    return {'status':[f'{n}_st_{k}' for k in RANK]+[f'{n}_noreport',f'{n}_nlisted_out'],
     'change':[f'{n}_d_prevgame',f'{n}_d_morning',f'{n}_prevfield',f'{n}_prevgame_rank'],
     'reason':[f'{n}_{k}' for k in rx],
     'days':[f'{n}_{k}' for k in ['streak','outstreak','days_on','prev_outstreak','prev_streak']],
     'age':['age'],'workload':['w_min7','w_games4','w_team4'],'position':['guard','forward','center','height'],
     'tank':['wp','owp','gp','tank','latewp'],'month':['month']}
def lr(): return make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),LogisticRegression(C=0.3,max_iter=3000))
def gbm(): return lgb.LGBMClassifier(n_estimators=500,learning_rate=0.02,num_leaves=31,min_child_samples=200,subsample=0.8,subsample_freq=1,colsample_bytree=0.8,reg_lambda=5,verbose=-1,random_state=0)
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
for target in TARGETS:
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
    res=pd.DataFrame({k:cv(m,c,target) for k,(m,c) in cand.items()}).T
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
