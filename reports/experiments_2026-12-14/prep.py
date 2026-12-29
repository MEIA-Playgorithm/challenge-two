import pandas as pd, numpy as np, glob, sys, time
D='/home/pedrofvgomes/Desktop/mestrado/challenge-two/data/csv/'
E=D+'kaggle_eoinamoore_historical_nba/'
C='/tmp/claude-1000/s/192194498141/scratchpad/exp/cache/'
def prep(path,name,chunk=200000):
    out=[]; t=time.time()
    for df in pd.read_csv(path,chunksize=chunk,low_memory=False,dtype={'gameId':str,'gameSubLabel':str,'gameLabel':str,'comment':str,'startingPosition':str,'numMinutes':str}):
        gid=df.gameId.astype(str).str.replace(r'\.0$','',regex=True).str.zfill(10)
        df=df.assign(gameId=gid)
        season=2000+pd.to_numeric(gid.str[3:5],errors='coerce')
        keep=gid.str.startswith('002')&(season>=2010)&(season<=2026)
        df=df[keep].assign(season=season[keep].astype(int))
        out.append(df)
    df=pd.concat(out,ignore_index=True)
    for c in df.columns:
        if df[c].dtype==object: df[c]=df[c].astype('string')
    df.to_parquet(C+name+'.parquet'); print(name,df.shape,round(time.time()-t),'s',flush=True)
prep(E+'Games.csv','games')
prep(E+'TeamStatistics.csv','team')
prep(E+'TeamStatisticsExtended.csv','team_ext')
prep(E+'PlayerStatistics.csv','player')
prep(E+'PlayerStatisticsExtended.csv','player_ext')
pd.read_csv(E+'Players.csv').to_parquet(C+'players.parquet')
inj=pd.concat([pd.read_csv(f,low_memory=False,dtype=str) for f in sorted(glob.glob(D+'sportsdataverse_injuries/*.csv'))],ignore_index=True)
inj.to_parquet(C+'injuries.parquet'); print('injuries',inj.shape)
# coverage
for n in ['team','team_ext','player','player_ext']:
    d=pd.read_parquet(C+n+'.parquet')
    key=[c for c in ['offensiveRating','usagePercentage','pace','possessions','numMinutes','playerteamId','startingPosition','benchPoints','pointsInThePaint','estimatedPace','offensiveRebounds','reboundsOffensive','comment'] if c in d.columns]
    print(n); print(d.groupby('season')[key].apply(lambda x:x.notna().mean().round(2)).assign(rows=d.groupby('season').size()).to_string())
