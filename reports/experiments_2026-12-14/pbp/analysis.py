import pandas as pd, numpy as np, json, scipy.sparse as sp
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.metrics import log_loss, brier_score_loss, accuracy_score
rng=np.random.default_rng(0); out={}
C='/tmp/claude-1000/s/192194498141/scratchpad/exp/cache/'
S=pd.read_parquet('stints.parquet'); E=pd.read_parquet('pev.parquet')
pl=pd.read_parquet(C+'player.parquet',columns=['personId','gameId','playerteamId','startingPosition']).dropna(subset=['personId','playerteamId'])
pl['gid']=pl.gameId.astype(int); pl['pid']=pl.personId.astype(int); pl['starter']=pl.startingPosition.fillna('').str.len()>0
# ---- player stints (merge consecutive within period)
rows=[]
for side,tm in (('home5','H'),('away5','A')):
    x=S[['gid','period','t0','t1',side,tm,'season']].explode(side).rename(columns={side:'pid',tm:'team'}); rows.append(x)
P=pd.concat(rows); P['pid']=P.pid.astype(int); P=P.sort_values(['gid','pid','t0'])
brk=(P.gid!=P.gid.shift())|(P.pid!=P.pid.shift())|(P.period!=P.period.shift())|(P.t0>P.t1.shift()+1e-6)
P['sid']=brk.cumsum()
PS=P.groupby('sid').agg(gid=('gid','first'),pid=('pid','first'),team=('team','first'),period=('period','first'),season=('season','first'),a=('t0','min'),b=('t1','max')).reset_index()
PS=PS.merge(pl[['gid','pid','starter']],on=['gid','pid'],how='left'); PS['starter']=PS.starter.fillna(False)
PS['len']=(PS.b-PS.a)/60
# ---- task 2 fatigue: production by 4-min block since entry, player-season fixed effect
w={'pts':1,'reb':1.2,'ast':1.5}
Ev=E[E.kind.isin(w)].copy(); Ev['val']=Ev.v*Ev.kind.map(w)
Ev=Ev.merge(PS[['sid','gid','pid','a','b']],on=['gid','pid'])
Ev=Ev[(Ev.t>Ev.a)&(Ev.t<=Ev.b)]; Ev['k']=np.minimum(((Ev.t-Ev.a-1e-9)//240).astype(int),4)
# exposure per bin
K=5; ex=np.zeros((len(PS),K))
for k in range(K):
    lo=PS.a+240*k; hi=PS.b if k==K-1 else np.minimum(PS.b,PS.a+240*(k+1)); ex[:,k]=np.clip(hi-lo,0,None)/60
for k in range(K): PS[f'ex{k}']=ex[:,k]
# cumulative prior minutes in game at stint start
PS=PS.sort_values(['gid','pid','a']); PS['cum']=PS.groupby(['gid','pid']).len.cumsum()-PS.len
obs=Ev.groupby(['sid','k']).val.sum().unstack(fill_value=0).reindex(columns=range(K),fill_value=0)
for k in range(K): PS[f'o{k}']=PS.sid.map(obs[k]).fillna(0)
tot=PS.groupby(['pid','season'])[[f'o{k}' for k in range(K)]+[f'ex{k}' for k in range(K)]].sum()
rate=(tot[[f'o{k}' for k in range(K)]].sum(1)/tot[[f'ex{k}' for k in range(K)]].sum(1)).rename('r')
PS=PS.join(rate,on=['pid','season'])
def fatigue(D,label):
    D=D[D.r.notna()]
    for k in range(K): D[f'e{k}']=D[f'ex{k}']*D.r
    G=D.groupby('gid')[[f'o{k}' for k in range(K)]+[f'e{k}' for k in range(K)]].sum().values
    def ratios(Wt):
        s=Wt@G; return s[:K]/s[K:]
    base=ratios(np.ones(len(G)))
    bs=np.array([ratios(rng.multinomial(len(G),np.ones(len(G))/len(G)).astype(float)) for _ in range(200)])
    rel=bs/bs[:,[0]]; ks=np.arange(K)
    expo=D[[f'ex{k}' for k in range(K)]].sum().values
    slope=lambda r: -np.polyfit(ks[:4],r[:4],1,w=np.sqrt(expo[:4]))[0]  # bins 0-3 (0-16 min)
    sl=np.array([slope(r) for r in rel])
    out[label]=dict(ratio_by_block=list(np.round(base/base[0],3)),ci_low=list(np.round(np.percentile(rel,2.5,0),3)),ci_high=list(np.round(np.percentile(rel,97.5,0),3)),
        exposure_min=list(np.round(expo).astype(int)),fatigue_per_block=round(slope(base/base[0]),4),fatigue_ci=list(np.round(np.percentile(sl,[2.5,97.5]),4)))
    print(label,out[label])
fatigue(PS[PS.season<=2024].copy(),'fatigue_2020_2024')



# cumulative minutes effect: ratio by cum-min bucket at stint start, first 4 min of stint only
D=PS[(PS.season<=2024)&PS.r.notna()].copy(); D['cb']=pd.cut(D.cum,[-1,0.01,8,16,24,32,60],labels=['0','0-8','8-16','16-24','24-32','32+'])
cu=D.groupby('cb',observed=True).apply(lambda x: pd.Series({'ratio':x.o0.sum()/(x.ex0*x.r).sum(),'min':x.ex0.sum()}))
out['cumulative_minutes_ratio_first4']=cu.round(3).reset_index().to_dict('records'); print(cu)
# ---- task 4 patterns
L=PS[PS.season<=2024]
out['stint_len_quantiles']=L.groupby('starter').len.quantile([.1,.25,.5,.75,.9]).round(2).unstack().to_dict('index')
out['stints_per_player_game']=L.groupby(['gid','pid','starter']).size().groupby('starter').mean().round(2).to_dict()
first=L.sort_values('a').groupby(['gid','pid']).first(); 
out['starter_first_exit_min_median']=round(float(first[first.starter].b.div(60).median()),2)
bench=first[~first.starter]; out['bench_first_entry_min_median']=round(float(bench.a.div(60).median()),2)
# sub-ins per team per 4-min block
S2=S[S.season<=2024].sort_values(['gid','t0'])
ins=[]
for side,tm in (('home5','H'),('away5','A')):
    prev=S2.groupby('gid')[side].shift()
    n=[len(set(c)-set(p)) if isinstance(p,(list,np.ndarray)) else 0 for c,p in zip(S2[side],prev)]
    ins.append(pd.DataFrame({'gid':S2.gid,'blk':np.minimum((S2.t0//240).astype(int),11),'n':n,'ot':S2.t0>=2880}))
I=pd.concat(ins); I=I[~I.ot]
perblk=I.groupby('blk').n.sum()/ (I.gid.nunique()*2)
out['sub_ins_per_team_per_block']=perblk.round(2).tolist(); print('subins/block',perblk.round(2).tolist())
# margin at block ends from pbp
d=pd.read_parquet('pbp.parquet',columns=['gameId','period','clock','scoreHome','scoreAway','orderNumber'])
import re
d['rem']=d.clock.str.extract(r'PT(\d+)M([\d.]+)S').astype(float).pipe(lambda x:x[0]*60+x[1])
d=d[d.period<=4]; d['t']=(d.period-1)*720+720-d.rem; d=d.sort_values(['gameId','orderNumber'])
d[['scoreHome','scoreAway']]=d[['scoreHome','scoreAway']].apply(pd.to_numeric,errors='coerce'); d[['scoreHome','scoreAway']]=d.groupby('gameId')[['scoreHome','scoreAway']].ffill().fillna(0)
d['blk']=np.ceil(d.t/240).clip(1,12).astype(int)
M=d.groupby(['gameId','blk']).last()[['scoreHome','scoreAway']]; M['m']=M.scoreHome-M.scoreAway; M=M.reset_index()
M['season']=2000+M.gameId.astype(int)//100000%100; M=M[M.season<=2024]
Mw=M.pivot(index='gameId',columns='blk',values='m').ffill(axis=1)
out['P_abs_margin_ge20_by_block']=(Mw.abs()>=20).mean().round(3).tolist(); out['P_abs_margin_ge15_by_block']=(Mw.abs()>=15).mean().round(3).tolist()
# context persistence proxy: margin state lead>=6 / close / trail<=-6 from home view, block to block
cat=np.sign(np.where(Mw.abs()>=6,Mw,0)); same=(cat[:,1:]==cat[:,:-1]).mean(); out['margin_state_persistence']=round(float(same),3)
# within-block team stat context: block-level ast share vs reb share of team value; label by which is above its mean by 0.5 sd
Ev2=E[E.kind.isin(['reb','ast'])].merge(pl[['gid','pid','playerteamId']],on=['gid','pid']); Ev2['blk']=np.minimum((Ev2.t//240).astype(int),11)
B=Ev2.pivot_table(index=['gid','playerteamId','blk'],columns='kind',values='v',aggfunc='sum',fill_value=0).reset_index()
z=lambda x:(x-x.mean())/x.std(); B['za']=z(B.ast); B['zr']=z(B.reb)
B['ctx']=np.where((B.za-B.zr)>0.7,'play',np.where((B.zr-B.za)>0.7,'reb','bal'))
B=B.sort_values(['gid','playerteamId','blk']); B['nx']=B.groupby(['gid','playerteamId']).ctx.shift(-1)
Bv=B.dropna(subset=['nx']); out['stat_context_persistence']=round(float((Bv.ctx==Bv.nx).mean()),3)
out['stat_context_persistence_if_independent']=round(float((B.ctx.value_counts(normalize=True)**2).sum()),3)
# margin effect on starters in Q4: starter share of Q4 minutes by |margin| after Q3
q4=PS[(PS.period==4)&(PS.season<=2024)].copy(); q4['mn']=q4.len
mm=Mw[9].rename('m3'); q4=q4.join(mm,on='gid')
sh=q4.groupby(['gid','team']).apply(lambda x:x[x.starter].mn.sum()/x.mn.sum()).rename('share').reset_index().join(mm,on='gid')
sh['bucket']=pd.cut(sh.m3.abs(),[-1,5,10,15,20,25,100])
out['starter_share_Q4_by_abs_margin_after_Q3']={str(k):round(v,3) for k,v in sh.groupby('bucket',observed=True).share.mean().items()}
# fouls: starters, 2nd foul in Q1 -> on-court share of rest of Q1
F=E[E.kind=='foul'].merge(pl[['gid','pid','starter']],on=['gid','pid']); F=F[F.starter].sort_values('t'); F['n']=F.groupby(['gid','pid']).cumcount()+1
f2=F[(F.n==2)&(F.t<600)]
on=PS[PS.period==1][['gid','pid','a','b']]
def share_after(gid,pid,t0):
    s=on[(on.gid==gid)&(on.pid==pid)]; return np.clip(np.minimum(s.b,720)-np.maximum(s.a,t0),0,None).sum()/(720-t0)
samp=f2.sample(min(3000,len(f2)),random_state=0)
out['starter_Q1_oncourt_share_after_2nd_foul']=round(float(np.mean([share_after(r.gid,r.pid,r.t) for r in samp.itertuples()])),3)
# control: starters on court at same time with <=1 foul
ctrl=[]
for r in samp.head(1500).itertuples():
    c=on[(on.gid==r.gid)&(on.a<=r.t)&(on.b>=r.t)&(on.pid!=r.pid)]
    c=c[c.pid.isin(pl[(pl.gid==r.gid)&pl.starter].pid)]
    for q in c.pid: 
        if F[(F.gid==r.gid)&(F.pid==q)&(F.t<=r.t)].shape[0]<=1: ctrl.append(share_after(r.gid,q,r.t))
out['starter_Q1_oncourt_share_control']=round(float(np.mean(ctrl)),3)
# foul trouble by block: starter has fouls >= threshold (Q1:2, Q2:3, Q3:4, Q4:5) at block end
F['blk']=np.minimum((F.t//240).astype(int),11)
st=pl[pl.starter&pl.gid.isin(set(PS[PS.season<=2024].gid))][['gid','pid']]
ft=[]
for b in range(12):
    thr=[2,3,4,5][b//3]; c=F[F.t<=(b+1)*240].groupby(['gid','pid']).size()
    ft.append(round(float((st.set_index(['gid','pid']).index.map(lambda x:c.get(x,0))>=thr).mean()),3))
out['P_starter_in_foul_trouble_by_block']=ft
json.dump(out,open('analysis.json','w'),indent=1,default=str); print(json.dumps(out,default=str)[:4000])
PS.to_parquet('player_stints.parquet')
