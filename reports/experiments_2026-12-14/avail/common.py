import pandas as pd, numpy as np
C='/tmp/claude-1000/s/192194498141/scratchpad/exp/cache/'
r=lambda n:pd.read_parquet(C+n+'.parquet')
def load():
    g=r('games'); g['tip']=pd.to_datetime(g.gameDateTimeEst); g['date']=g.tip.dt.normalize()
    g=g[g.season>=2017]
    p=r('player'); p=p[p.season>=2017].copy()
    p['min']=pd.to_numeric(p.numMinutes,errors='coerce').fillna(0)
    p=p.drop(columns=['gameDate']).merge(g[['gameId','date','hometeamId','awayteamId']],on='gameId')
    p['team']=p.playerteamId.fillna(pd.Series(np.where(p.home==1,p.hometeamId,p.awayteamId),index=p.index)).astype('int64')
    p['pid']=p.personId.astype('int64')
    pe=r('player_ext'); pe=pe[pe.season==2021][['gameId','personId','startingPosition']]
    print('ext 2021 start share',pe.startingPosition.notna().mean())
    p=p.merge(pe.rename(columns={'personId':'pid','startingPosition':'sp2'}),on=['gameId','pid'],how='left')
    p['started']=(p.startingPosition.fillna(p.sp2).fillna('')!='').astype(int)
    i=r('injuries'); i['season']=i.season.astype(int)-1
    i['dt']=pd.to_datetime(i.report_datetime)
    return g,p,i
