import pandas as pd, numpy as np
C='../cache/'
def mins(s):
    s=s.astype('object'); c=s.astype(str).str.contains(':',na=False)
    out=pd.to_numeric(s.where(~c),errors='coerce')
    if c.any():
        a=s[c].astype(str).str.split(':',expand=True).astype(float); out.loc[c]=a[0]+a[1]/60
    return out
S={'points':'pts','reboundsTotal':'reb','assists':'ast','steals':'stl','blocks':'blk','turnovers':'tov','fieldGoalsAttempted':'fga',
   'threePointersMade':'tpm','threePointersAttempted':'tpa','freeThrowsAttempted':'fta','foulsPersonal':'pf','numMinutes':'min'}
EXT=['usagePercentage','assistPercentage','reboundPercentage','offensiveReboundPercentage','defensiveReboundPercentage','trueShootingPercentage','playerImpactEstimate',
     'percentTeamFieldGoalsAttempted','percentTeamPoints','percentTeamAssists','percentTeamRebounds','percentTeamThreePointersAttempted','percentTeamTurnovers','percentTeamSteals','percentTeamBlocks']
g=pd.read_parquet(C+'games.parquet'); g=g[g.season<=2025].copy()
g['date']=pd.to_datetime(g.gameDateTimeEst.astype(str).str[:10])
p=pd.read_parquet(C+'player.parquet'); p=p[p.season<=2025].copy()
p=p.drop_duplicates(['gameId','personId']).merge(g[['gameId','date','hometeamId','awayteamId']],on='gameId')
p['home']=p.home.astype(int)
p['team']=p.playerteamId.fillna(pd.Series(np.where(p.home==1,p.hometeamId,p.awayteamId),index=p.index)).astype(int)
p['opp']=np.where(p.team==p.hometeamId,p.awayteamId,p.hometeamId)
p['numMinutes']=mins(p.numMinutes)
p=p[p.numMinutes>0].rename(columns=S)
p['pid']=p.personId.astype(int)
p=p.sort_values(['pid','date','gameId']).reset_index(drop=True)
stats=list(S.values())
gr=p.groupby(['pid','season'],sort=False)
p['history_count']=gr.cumcount()
def shifted(cols): return p.groupby(['pid','season'],sort=False)[cols].shift()
key=[p.pid,p.season]
def roll(df,w): return df.groupby(key,sort=False).rolling(w,min_periods=1).mean().reset_index(level=[0,1],drop=True).sort_index()
def ewm(df,h): return df.groupby(key,sort=False).ewm(halflife=h).mean().reset_index(level=[0,1],drop=True).sort_index()
prev=shifted(stats)
F={}  # group -> columns
new={}
def add(group,frame):
    for c in frame.columns: new[c]=frame[c].astype('float32')
    F.setdefault(group,[]).extend(frame.columns)
# base: app features
gap=(p.date-gr.date.shift()).dt.days
base=pd.DataFrame({'home':p.home,'hist':p.history_count.clip(upper=10),'rest_days':gap.clip(upper=30)})
r5,r10=roll(prev,5),roll(prev,10)
for s in ['pts','reb','ast','stl','blk','tov','fga']:
    base[s+'_l5']=r5[s]; base[s+'_l10']=r10[s]
add('base',base)
add('bl',pd.DataFrame({'tpm_l10':r10.tpm,'min_l10b':r10['min']},index=p.index))
# p1
ps=[s for s in stats if s not in('min','pf')]
e3,e10=ewm(prev[ps],3),ewm(prev[ps],10)
sm=prev[ps].groupby(key,sort=False).expanding().mean().reset_index(level=[0,1],drop=True).sort_index()
ss=p.groupby(['pid','season'])[ps].agg(['sum','count'])
lg=p.groupby('season')[ps].mean()
pm=pd.DataFrame({s:(ss[(s,'sum')]+20*lg[s].reindex(ss.index.get_level_values(1)).values)/(ss[(s,'count')]+20) for s in ps},index=ss.index)
pm.index=pm.index.set_levels(pm.index.levels[1]+1,level=1)
pv=pm.reindex(pd.MultiIndex.from_arrays([p.pid,p.season]))
pv.index=p.index
pv=pv.fillna(pd.DataFrame(lg.reindex(p.season-1).values,index=p.index,columns=ps))
add('p1',pd.concat([e3.add_suffix('_e3'),e10.add_suffix('_e10'),sm.add_suffix('_season'),pv.add_suffix('_prev'),(e3-sm).add_suffix('_trend')],axis=1))
add('p1',pd.DataFrame({'n_games':p.history_count,'prev_games':ss[('pts','count')].rename(lambda x:x).reindex(pd.MultiIndex.from_arrays([p.pid,p.season-1])).fillna(0).values},index=p.index))
# p2 advanced
x=pd.read_parquet(C+'player_ext.parquet',columns=['gameId','personId']+EXT)
x['pid']=x.personId.astype(int); x=x.drop(columns='personId').drop_duplicates(['gameId','pid'])
ex=p[['gameId','pid']].merge(x,how='left',on=['gameId','pid'])[EXT]
ex['fga_pm']=p.fga/p['min']; ex['fta_pm']=p.fta/p['min']; ex['tpa_share']=p.tpa/p.fga.where(p.fga>0); ex['chances_pm']=(p.fga+.44*p.fta+p.tov+p.ast)/p['min']
for s in ['pts','reb','ast','stl','blk','tov','tpm']: ex[s+'_pm']=p[s]/p['min']
px=ex.groupby(key,sort=False).shift()
add('p2',pd.concat([roll(px,10).add_suffix('_x10'),ewm(px,4).add_suffix('_x4')],axis=1))
# p3 minutes
st=p.startingPosition.notna().astype(float)
p['starter']=st
ps3=shifted(['min','pf','starter'])
m=pd.DataFrame(index=p.index)
for w in (3,5,10):
    rr=roll(ps3,w); m[f'min_l{w}']=rr['min']; m[f'start_l{w}']=rr['starter']; m[f'pf_l{w}']=rr['pf']
m['min_last']=ps3['min']; m['start_last']=ps3.starter
m['min_season']=ps3['min'].groupby(key,sort=False).expanding().mean().reset_index(level=[0,1],drop=True).sort_index()
m['min_e3']=ewm(ps3[['min']],3)['min']; m['min_std10']=ps3['min'].groupby(key,sort=False).rolling(10,min_periods=2).std().reset_index(level=[0,1],drop=True).sort_index()
pmn=p.groupby(['pid','season'])['min'].mean(); m['min_prev']=pmn.reindex(pd.MultiIndex.from_arrays([p.pid,p.season-1])).values
m['gap_days']=gap.clip(upper=200)
tg=pd.concat([g[['gameId','date','season','hometeamId']].rename(columns={'hometeamId':'team'}),g[['gameId','date','season','awayteamId']].rename(columns={'awayteamId':'team'})]).sort_values(['team','date'])
tg['tno']=tg.groupby(['team','season']).cumcount()
p['tno']=p.merge(tg[['gameId','team','tno']],how='left',on=['gameId','team']).tno.values
same=p.groupby(['pid','season']).team.shift()==p.team
m['missed']=(p.tno-p.groupby(['pid','season']).tno.shift()-1).where(same).clip(lower=0)
m['new_team']=(~same).astype(float)
ret=(m.missed>=3)
blk=ret.astype(int).groupby(key).cumsum()
m['since_return']=p.groupby([p.pid,p.season,blk]).cumcount().where(blk>0,99).clip(upper=20)
m['b2b']=(gap==1).astype(float)
m['d7']=(pd.Series(1,index=pd.MultiIndex.from_arrays([p.pid,p.date])).groupby(level=0).rolling('7D',on=None,level=1).count().values-1) if False else (p.date-gr.date.shift(3)).dt.days.clip(upper=30)
add('p3',m)
# p4 opponent defence
pl=pd.read_parquet(C+'players.parquet'); pl=pl.drop_duplicates('personId').set_index('personId')
pos=pd.Series(np.where(pl.guard==1,0,np.where(pl.center==1,2,1)),index=pl.index)
p['pos']=p.pid.map(pos).fillna(1).astype(int)
ds=['pts','reb','ast','stl','blk','tov','tpm','min']
al=p.groupby(['opp','season','date','pos'])[ds].sum()
al=al[ds[:-1]].div(al['min'],axis=0)*36   # allowed per 36 minutes of that position group
al=al.reset_index().sort_values(['opp','pos','date'])
k=al.groupby(['opp','season','pos'])
sh=k[ds[:-1]].shift()
keys=[al.opp,al.season,al.pos]
a15=sh.groupby(keys).rolling(20,min_periods=3).mean().reset_index(level=[0,1,2],drop=True).sort_index()
# relative to league to date
lgd=al.groupby(['season','pos','date'])[ds[:-1]].mean().groupby(level=[0,1]).apply(lambda d:d.expanding().mean().shift()).droplevel([0,1])
rel=a15-lgd.reindex(pd.MultiIndex.from_frame(al[['season','pos','date']])).values
tmp=pd.concat([al[['opp','date','pos']],a15.add_suffix('_opos'),rel.add_suffix('_oposrel')],axis=1)
add('p4',p[['opp','date','pos']].merge(tmp,how='left',on=['opp','date','pos']).drop(columns=['opp','date','pos']).set_index(p.index))
te=pd.read_parquet(C+'team_ext.parquet'); te=te[te.season<=2025].copy()
te['date']=pd.to_datetime(te.gameDateTimeEst.astype(str).str[:10]); te['teamId']=te.teamId.astype(int)
tc=['defensiveRating','offensiveRating','pace','opponentEffectiveFieldGoalPercentage','reboundPercentage','opponentTurnoverPercentage','assists','reboundsTotal','teamScore','opponentScore']
te=te.sort_values(['teamId','date']).reset_index(drop=True)
tk=[te.teamId,te.season]
tr=te.groupby(tk)[tc].shift().groupby(tk).rolling(15,min_periods=1).mean().reset_index(level=[0,1],drop=True).sort_index()
tr=pd.concat([te[['teamId','date']],tr],axis=1)
def team_join(col,suffix,cols):
    return p[[col,'date']].merge(tr[['teamId','date']+cols],how='left',left_on=[col,'date'],right_on=['teamId','date'])[cols].add_suffix(suffix).set_index(p.index)
add('p4',team_join('opp','_opp',tc[:6]))
# p5 team context
add('p5',team_join('team','_own',['pace','offensiveRating','teamScore','assists','reboundsTotal']))
elo={};rows=[];last={}
for r in g.sort_values(['date','gameId']).itertuples():
    for t in (r.hometeamId,r.awayteamId):
        if last.get(t)!=r.season: elo[t]=1500+.75*(elo.get(t,1500)-1500); last[t]=r.season
    d=elo[r.hometeamId]+70-elo[r.awayteamId]
    rows.append((r.gameId,d))
    w=float(r.homeScore>r.awayScore); e=1/(1+10**(-d/400)); u=20*(w-e)
    elo[r.hometeamId]+=u; elo[r.awayteamId]-=u
ed=p.gameId.map(dict(rows))*np.where(p.team==p.hometeamId,1,-1)
add('p5',pd.DataFrame({'elo_diff':ed,'blowout':ed.abs()},index=p.index))
# injuries: latest report listing the game and team, published before 00:00 ET of game day
inj=pd.read_parquet(C+'injuries.parquet')
inj=inj.dropna(subset=['game_id','team_id']).copy()
inj['gameId']=inj.game_id.astype(str).str.replace(r'\.0$','',regex=True).str.zfill(10); inj['team']=pd.to_numeric(inj.team_id).astype(int)
inj['pid']=pd.to_numeric(inj.person_id,errors='coerce')
inj=inj.merge(g[['gameId','date']],on='gameId')
inj=inj[pd.to_datetime(inj.report_datetime)<inj.date]
inj=inj[inj.report_datetime==inj.groupby(['gameId','team']).report_datetime.transform('max')]
rep=inj[['gameId','team']].drop_duplicates()
il=inj.dropna(subset=['pid']).drop_duplicates(['gameId','team','pid']).copy(); il['pid']=il.pid.astype(int)
# each listed player's form from his last appearance before the game
h=p[['pid','date','season','team','pos','tno']].copy()
incl=p.groupby(['pid','season'],sort=False)[['min','pts','ast','reb']].rolling(10,min_periods=1).mean().reset_index(level=[0,1],drop=True).sort_index()
h=pd.concat([h,incl],axis=1)
x10=roll(ex[['usagePercentage']],10).usagePercentage; h['usg']=x10
o=il[il.current_status=='Out'][['gameId','team','pid','date']]
o=o.merge(g[['gameId','season']],on='gameId')
o=pd.merge_asof(o.sort_values('date'),h.drop(columns='season').assign(ldate=h.date,lseason=h.season).sort_values('date').rename(columns={'team':'lteam'}),on='date',by='pid',allow_exact_matches=False)
o=o[(o.lteam==o.team)&(o.lseason==o.season)]
o=o.merge(tg[['gameId','team','tno']].rename(columns={'tno':'gtno'}),on=['gameId','team'])
o['recent']=(o.gtno-o.tno)<=3
o['uw']=o.usg*o['min']
def agg(d,suf):
    return d.groupby(['gameId','team'])[['min','pts','ast','reb','uw']].sum().add_prefix('out_').add_suffix(suf)
v=rep.set_index(['gameId','team']).join([agg(o,''),agg(o[o.recent],'_new')]).fillna(0)
for q in range(3): v=v.join(o[o.pos==q].groupby(['gameId','team'])['min'].sum().rename(f'out_min_pos{q}')).fillna(0)
ij=p[['gameId','team','pid','pos']].merge(v.reset_index(),how='left',on=['gameId','team'])
ij['out_min_samepos']=np.select([ij.pos==0,ij.pos==1,ij.pos==2],[ij.out_min_pos0,ij.out_min_pos1,ij.out_min_pos2],np.nan)
own=ij[['gameId','pid']].merge(il[['gameId','pid','current_status']].drop_duplicates(['gameId','pid']),how='left',on=['gameId','pid']).current_status
iv=ij.drop(columns=['gameId','team','pid','pos']).set_index(p.index)
iv['has_report']=iv.out_min.notna().astype(float)
for s in ['Questionable','Doubtful','Probable','Out']: iv['own_'+s]=(own==s).values.astype(float)
add('p5',iv)
# p6 bio
b=pl.reindex(p.pid)
b.index=p.index
add('p6',pd.DataFrame({'age':(p.date-pd.to_datetime(b.birthDate.astype(str).str[:10],errors='coerce')).dt.days/365.25,'height':b.heightInches,'weight':b.bodyWeightLbs,
    'draft':b.draftNumber.where(b.draftNumber>0,61),'years':p.season-b.fromYear,'pos':p.pos},index=p.index))
d=pd.concat([p[['gameId','pid','season','history_count','min','pts','reb','ast','stl','blk','tov','tpm']].rename(columns={'history_count':'hc'}),pd.DataFrame(new,index=p.index)],axis=1)
d=d[d.hc>=5].reset_index(drop=True)
d.to_parquet('feats.parquet')
import json; json.dump(F,open('groups.json','w'))
print(d.shape,{k:len(v) for k,v in F.items()}); print(d.groupby('season')[['has_report','out_min','usagePercentage_x10','min_last']].mean().round(2)); print(d.groupby('season').size())
