import pandas as pd, numpy as np, re
C='/tmp/claude-1000/s/192194498141/scratchpad/exp/cache/'
d=pd.read_parquet('pbp.parquet')
d['season']=2000+(d.gameId//100000%100).astype(int)
d=d[d.season<=2025]
def secs(c):
    m=re.match(r'PT(\d+)M([\d.]+)S',c or '');return int(m.group(1))*60+float(m.group(2)) if m else np.nan
d['rem']=d.clock.map(secs)
d['plen']=np.where(d.period<=4,720,300)
d['t']=np.where(d.period<=4,(d.period-1)*720,2880+(d.period-5)*300)+d.plen-d.rem
d=d.sort_values(['gameId','orderNumber','actionNumber']).reset_index(drop=True)
pl=pd.read_parquet(C+'player.parquet',columns=['personId','gameId','playerteamId','startingPosition','numMinutes','foulsPersonal','points','reboundsTotal','assists'])
pl['gid']=pl.gameId.astype(int); pl=pl[pl.gid.isin(set(d.gameId.astype(int)))&pl.playerteamId.notna()&pl.personId.notna()]
g=pd.read_parquet(C+'games.parquet',columns=['gameId','hometeamId','awayteamId']); g['gid']=g.gameId.astype(int); g=g.set_index('gid')
team_of={}; starters={}
for r in pl.itertuples():
    team_of[(r.gid,int(r.personId))]=int(r.playerteamId)
    if isinstance(r.startingPosition,str) and r.startingPosition: starters.setdefault((r.gid,int(r.playerteamId)),[]).append(int(r.personId))
stints=[]; pev=[]  # pev: player events (gid, pid, t, kind)
bad=0
for gid,G in d.groupby('gameId',sort=False):
    gid=int(gid)
    if gid not in g.index: continue
    H,A=int(g.at[gid,'hometeamId']),int(g.at[gid,'awayteamId'])
    on={H:list(starters.get((gid,H),[]))[:5],A:list(starters.get((gid,A),[]))[:5]}
    prev_end={H:on[H][:],A:on[A][:]}
    at=G.actionType.str.lower().values; st=G.subType.fillna('').str.lower().values
    pid=G.personId.fillna(0).astype(int).values; ast=G.assistPersonId.fillna(0).astype(int).values
    per=G.period.astype(int).values; t=G.t.values; sh=G.scoreHome.astype(float).ffill().fillna(0).values; sa=G.scoreAway.astype(float).ffill().fillna(0).values
    res=G.shotResult.fillna('').values; sv=np.where(G.actionType.str.lower().values=='3pt',3,2)
    for p in sorted(set(per)):
        idx=np.where(per==p)[0]
        if p>1:
            first={}
            for i in idx:
                for q,kind in ((pid[i], 'sub'+st[i] if at[i]=='substitution' else 'ev'),(ast[i],'ev')):
                    if q and q not in first and (gid,q) in team_of: first[q]=kind
            for T in (H,A):
                c=[q for q,k in first.items() if team_of[(gid,q)]==T and k in ('ev','subout')]
                if len(c)<5: c+= [q for q in prev_end[T] if q not in c and first.get(q)!='subin'][:5-len(c)]
                if len(c)!=5: bad+=1
                on[T]=c[:5]
        cur_start=t[idx[0]] if len(idx) else 0; s0=(sh[idx[0]-1] if idx[0]>0 else 0, sa[idx[0]-1] if idx[0]>0 else 0)
        cnt={H:np.zeros(4),A:np.zeros(4)}  # fga,fta,oreb,tov
        pstart=(p-1)*720 if p<=4 else 2880+(p-5)*300; pend=pstart+(720 if p<=4 else 300)
        cur_start=pstart; 
        def close(i_end,tend,score):
            stints.append((gid,p,cur_start,tend,tuple(sorted(on[H])),tuple(sorted(on[A])),score[0]-s0[0],score[1]-s0[1],*cnt[H],*cnt[A]))
        for i in idx:
            if at[i]=='substitution':
                T=team_of.get((gid,pid[i]))
                if T is None: continue
                new=on[T][:]
                if st[i]=='out' and pid[i] in new: new.remove(pid[i])
                elif st[i]=='in' and pid[i] not in new: new.append(pid[i])
                if new!=on[T]:
                    if t[i]>cur_start and len(on[H])==5 and len(on[A])==5:
                        close(i,t[i],(sh[i],sa[i])); s0=(sh[i],sa[i]); cur_start=t[i]; cnt={H:np.zeros(4),A:np.zeros(4)}
                    elif t[i]>cur_start: cur_start=t[i]; s0=(sh[i],sa[i]); cnt={H:np.zeros(4),A:np.zeros(4)}
                    on[T]=new
                continue
            T=team_of.get((gid,pid[i]))
            if T is not None:
                if at[i] in ('2pt','3pt'): cnt[T][0]+=1
                elif at[i]=='freethrow': cnt[T][1]+=1
                elif at[i]=='rebound' and st[i]=='offensive': cnt[T][2]+=1
                elif at[i]=='turnover': cnt[T][3]+=1
                k=None
                if at[i] in ('2pt','3pt','freethrow') and res[i]=='Made': pev.append((gid,pid[i],t[i],'pts',sv[i] if at[i]!='freethrow' else 1))
                elif at[i]=='rebound': pev.append((gid,pid[i],t[i],'reb',1))
                elif at[i]=='foul': pev.append((gid,pid[i],t[i],'foul',1))
            if ast[i] and (gid,ast[i]) in team_of: pev.append((gid,ast[i],t[i],'ast',1))
        if len(on[H])==5 and len(on[A])==5 and pend>cur_start: close(idx[-1],pend,(sh[idx[-1]],sa[idx[-1]]))
        prev_end={H:on[H][:],A:on[A][:]}
cols=['gid','period','t0','t1','home5','away5','hpts','apts','hfga','hfta','horeb','htov','afga','afta','aoreb','atov']
S=pd.DataFrame(stints,columns=cols); S['H']=S.gid.map(g.hometeamId); S['A']=S.gid.map(g.awayteamId)
S['season']=2000+S.gid//100000%100
S['home5']=S.home5.map(list); S['away5']=S.away5.map(list)
S.to_parquet('stints.parquet'); pd.DataFrame(pev,columns=['gid','pid','t','kind','v']).to_parquet('pev.parquet')
print('bad period lineups',bad,'stints',len(S))
# validation: minutes per player
rows=[]
for side in ('home5','away5'):
    x=S[['gid',side,'t0','t1']].explode(side); x['sec']=x.t1-x.t0; rows.append(x.rename(columns={side:'pid'})[['gid','pid','sec']])
m=pd.concat(rows).groupby(['gid','pid']).sec.sum().div(60).rename('rec').reset_index()
pl['pid']=pl.personId.astype(int); pl['box']=pd.to_numeric(pl.numMinutes,errors='coerce').fillna(0)
v=pl[['gid','pid','box']].merge(m,on=['gid','pid'],how='outer').fillna(0); v=v[(v.box>0)|(v.rec>0)]
v['season']=2000+v.gid//100000%100; v['err']=(v.rec-v.box).abs()
print(v.groupby('season').agg(mae=('err','mean'),within1=('err',lambda e:(e<=1).mean()),within0_2=('err',lambda e:(e<=0.2).mean()),n=('err','size')))
gm=v.groupby('gid').err.max(); print('games all players within 1 min:', (gm<=1).mean())
v.to_parquet('minutes_check.parquet')
