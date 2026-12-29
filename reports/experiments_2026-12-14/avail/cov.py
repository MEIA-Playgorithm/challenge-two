from common import *
D=pd.read_parquet('features.parquet'); g,p,i=load()
pp=p[p.gameId.isin(set(D.gid))&(p['min']>0)]
keys=set(zip(D.gid,D.pid)); tg=set(zip(D.gid,D.team))
m=[(a,b) in keys for a,b,t in zip(pp.gameId,pp.pid,pp.team) if (a,t) in tg]
print('rows',len(D),'team-games',len(tg),'appearances covered',round(float(np.mean(m)),4),'listed-only share',round(float(1-D.recent.mean()),4))
print(D.groupby('season')[['played','p20','start','recent']].mean().round(3).assign(n=D.groupby('season').size()).to_string())
