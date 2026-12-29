import pandas as pd, numpy as np, scipy.sparse as sp, json
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.metrics import log_loss, brier_score_loss, accuracy_score
C='/tmp/claude-1000/s/192194498141/scratchpad/exp/cache/'
S=pd.read_parquet('stints.parquet')
S['hposs']=S.hfga+0.44*S.hfta-S.horeb+S.htov; S['aposs']=S.afga+0.44*S.afta-S.aoreb+S.atov
S=S[(S.hposs+S.aposs)>0]
def design(D,idx):
    n=len(D); r=[];c=[];v=[]; y=[]; wt=[]; home=[]
    rows=0
    for o5,d5,pts,poss,h in [(D.home5,D.away5,D.hpts,D.hposs,1),(D.away5,D.home5,D.apts,D.aposs,0)]:
        for i,(o,dd) in enumerate(zip(o5,d5)):
            for p in o: r.append(rows+i);c.append(idx[p]);v.append(1)
            for p in dd: r.append(rows+i);c.append(len(idx)+idx[p]);v.append(1)
        y+=list(100*pts/np.maximum(poss,0.5)); wt+=list(np.maximum(poss,0)); home+=[h]*n; rows+=n
    X=sp.csr_matrix((v,(r,c)),shape=(rows,2*len(idx))); X=sp.hstack([X,sp.csr_matrix(np.array(home)[:,None])]).tocsr()
    return X,np.array(y),np.array(wt)
def fit(season,alpha,prior=None):
    D=S[S.season==season]; ps=sorted(set(np.concatenate(D.home5.values.tolist()+D.away5.values.tolist())))
    idx={p:i for i,p in enumerate(ps)}; X,y,wt=design(D,idx)
    off=np.zeros(X.shape[1])
    if prior is not None:
        for p,i in idx.items():
            if p in prior.index: off[i]=prior.at[p,'o']; off[len(idx)+i]=prior.at[p,'d']
    m=Ridge(alpha=alpha).fit(X,y-X@off,sample_weight=wt); b=m.coef_+off
    return pd.DataFrame({'o':b[:len(ps)],'d':-b[len(ps):2*len(ps)]},index=ps), m, idx
# alpha choice: fit 2021, predict 2022 stint points (out-of-sample, next season)
res={}
for a in [300,1000,3000,10000]:
    R,m,_=fit(2022,a); D=S[S.season==2023]
    def pred(o5,d5): return m.intercept_+sum(R.o.get(p,0) for p in o5)-sum(R.d.get(p,0) for p in d5)
    ph=np.array([pred(o,d) for o,d in zip(D.home5,D.away5)]); pa=np.array([pred(o,d) for o,d in zip(D.away5,D.home5)])
    yh=100*D.hpts/np.maximum(D.hposs,.5); ya=100*D.apts/np.maximum(D.aposs,.5)
    err=(np.sum(D.hposs*(yh-ph)**2)+np.sum(D.aposs*(ya-pa)**2))/(D.hposs.sum()+D.aposs.sum())
    base=(np.sum(D.hposs*(yh-m.intercept_)**2)+np.sum(D.aposs*(ya-m.intercept_)**2))/(D.hposs.sum()+D.aposs.sum())
    res[a]=(round(err,1),round(base,1)); print(a,res[a])
alpha=min(res,key=lambda a:res[a][0])
R={}; RP={}
for s in [2020,2022,2023,2024,2025]:
    R[s]=fit(s,alpha)[0]
    RP[s]=fit(s,alpha,prior=RP[s-1]*0.7 if s-1 in RP else None)[0]  # multi-year: shrink toward 0.7 x last season
pl=pd.read_parquet(C+'player.parquet',columns=['personId','gameId','playerteamId','numMinutes','points','reboundsTotal','assists','steals','blocks','turnovers','plusMinusPoints','gameDateTimeEst']).dropna(subset=['personId','playerteamId'])
pl['gid']=pl.gameId.astype(int); pl['pid']=pl.personId.astype(int); pl['tm']=pl.playerteamId.astype(int); pl['min']=pd.to_numeric(pl.numMinutes,errors='coerce').fillna(0)
pl['season']=2000+pl.gid//100000%100; pl=pl[pl.gid//10000000==2]  # regular season
# box-score prior: regress season RAPM net on per-36 box (fit on 2020-2022 only), predict next-season prior from previous season box
agg=pl.groupby(['pid','season'])[['min','points','reboundsTotal','assists','steals','blocks','turnovers','plusMinusPoints']].sum()
per=agg.iloc[:,1:].div(agg['min'].clip(lower=1),axis=0)*36; per['min']=agg['min']
tr=[]
for s in (2020,2022):
    x=per.xs(s,level='season'); x=x[x['min']>=200].join(R[s]); tr.append(x.dropna())
tr=pd.concat(tr); feats=['points','reboundsTotal','assists','steals','blocks','turnovers','plusMinusPoints']
from sklearn.linear_model import LinearRegression
bo=LinearRegression().fit(tr[feats],tr.o,sample_weight=tr['min']); bd=LinearRegression().fit(tr[feats],tr.d,sample_weight=tr['min'])
def boxprior(s):
    x=per.xs(s,level='season'); x=x[x['min']>=100]; return pd.DataFrame({'o':bo.predict(x[feats]),'d':bd.predict(x[feats])},index=x.index)
RB={s:fit(s,alpha,prior=boxprior(s))[0] for s in range(2022,2026)}  # same-season box prior (box known only after season: used as prior-season rating)
# ---- Elo
g=pd.read_parquet(C+'games.parquet'); g['gid']=g.gameId.astype(int); g=g[g.gid//10000000==2]
g['season']=2000+g.gid//100000%100; g=g[g.season>=2012].sort_values('gameDateTimeEst')
elo={}; ed=[]; cur=None
for r in g.itertuples():
    if r.season!=cur:
        cur=r.season; elo={k:1500+0.75*(v-1500) for k,v in elo.items()}
    h,a=elo.get(r.hometeamId,1500),elo.get(r.awayteamId,1500); ed.append(h-a+100)
    p=1/(1+10**(-(h-a+100)/400)); y=float(r.homeScore>r.awayScore); mov=abs(r.homeScore-r.awayScore)
    k=20*((mov+3)**0.8)/(7.5+0.006*abs(h-a+100)); elo[r.hometeamId]=h+k*(y-p); elo[r.awayteamId]=a-k*(y-p)
g['elo']=ed; g['y']=(g.homeScore>g.awayScore).astype(int); g=g[g.season>=2023]
# team rating: minutes-weighted prior-season rating of players, weights = minutes in team's earlier games this season
pl=pl.merge(g[['gid','gameDateTimeEst']].rename(columns={'gameDateTimeEst':'dt'}),on='gid').sort_values('dt')
def team_ratings(RT):
    out={}
    for s in range(2023,2026):
        prior=RT[s-1]; net=(prior.o+prior.d)
        P=pl[pl.season==s]
        for tm,T in P.groupby('tm'):
            acc={}
            for gid,GG in T.groupby('gid',sort=False):
                tot=sum(acc.values())
                out[(gid,tm)]=5*sum(m*net.get(p,-1.0) for p,m in acc.items())/tot if tot>0 else np.nan
                for p,m in zip(GG.pid,GG['min']): acc[p]=acc.get(p,0)+m
    return out
res2={}
for name,RT in [('rapm_prev',R),('rapm_multi_prev',RP),('rapm_boxprior_prev',RB)]:
    tr_=team_ratings(RT); g[name]=[tr_.get((i,h),np.nan)-tr_.get((i,a),np.nan) for i,h,a in zip(g.gid,g.hometeamId,g.awayteamId)]
gg=g.dropna(subset=['rapm_prev','rapm_multi_prev','rapm_boxprior_prev'])
trn=gg[gg.season==2023]; tst=gg[gg.season==2024]; fin=gg[gg.season==2025]
for cols in [['elo'],['rapm_prev'],['elo','rapm_prev'],['elo','rapm_multi_prev'],['rapm_boxprior_prev'],['elo','rapm_boxprior_prev']]:
    m=LogisticRegression(C=1.0).fit(trn[cols]/100,trn.y)
    r={}
    for lab,T in (('test2024',tst),('final2025_untouched',fin)):
        p=m.predict_proba(T[cols]/100)[:,1]; r[lab]=dict(logloss=round(log_loss(T.y,p),4),brier=round(brier_score_loss(T.y,p),4),acc=round(accuracy_score(T.y,p>.5),4),n=len(T))
    res2['+'.join(cols)]=r; print(cols,r)
top=R[2024].assign(net=lambda x:x.o+x.d).sort_values('net',ascending=False).head(10)
json.dump(dict(alpha_choice=res,alpha=alpha,win=res2,top10_2024=top.round(2).reset_index().to_dict('records'),
  year_to_year_corr=round(float(pd.concat([(R[2023].o+R[2023].d).rename('a'),(R[2024].o+R[2024].d).rename('b')],axis=1).dropna().corr().iloc[0,1]),3)),open('rapm.json','w'),indent=1,default=str)
print(open('rapm.json').read()[:3000])
