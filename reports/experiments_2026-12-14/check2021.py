import pandas as pd
p=pd.read_parquet('cache/player.parquet',columns=['gameId','season','personId','playerteamId','home','numMinutes','firstName','lastName'])
g=pd.read_parquet('cache/games.parquet',columns=['gameId','hometeamId','awayteamId'])
d=p[p.season.between(2019,2025)]
print(d.groupby('season').agg(rows=('gameId','size'),blank_team=('playerteamId',lambda s:s.isna().sum())))
x=p[p.season==2021].merge(g,on='gameId',how='left')
print('recoverable via home flag:',x.home.notna().mean().round(3), x.hometeamId.notna().mean().round(3))
