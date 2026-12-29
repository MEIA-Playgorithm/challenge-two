from common import *
g,p,i=load()
i=i[i.season<2026]
x=i[i.report_player_name.notna()&i.current_status.notna()]
print('AUDIT person_id match rate (rows with name+status)'); print(x.groupby('season').person_id.apply(lambda s:s.notna().mean()).round(4))
print(x.match_method.value_counts(normalize=True).round(4))
x=x.dropna(subset=['game_id','person_id','team_id']).copy()
x['pid']=x.person_id.astype('int64'); x=x.merge(g[['gameId','tip','date']].rename(columns={'gameId':'game_id'}),on='game_id')
ng=g[g.season.between(2018,2025)].groupby('season').size()
print('regular season games vs with any report'); print(pd.DataFrame({'games':ng,'with_report':x.groupby('season').game_id.nunique(),'first':x.groupby('season').date.min()}))
# tz consistency: last snapshot of a game minus tip, by tip hour
lm=((x.groupby(['game_id','tip','season']).dt.max().reset_index()))
lm['d']=(lm.dt-lm.tip).dt.total_seconds()/3600
print('median (last snapshot - tip) hours by tip hour'); print(lm[lm.season>=2021].groupby(lm.tip.dt.hour).d.agg(['count','median']).round(2))
box=p.set_index(['gameId','pid'])['min']
cuts={'midnight':x.date,'tip-90':x.tip-pd.Timedelta(minutes=90),'tip-60':x.tip-pd.Timedelta(minutes=60)}
res=[]
for n,c in cuts.items():
    y=x[x.dt<=c]
    y=y[y.dt==y.groupby(['game_id','team_id']).dt.transform('max')].drop_duplicates(['game_id','pid'],keep='last').copy()
    y['played']=box.reindex(pd.MultiIndex.from_frame(y[['game_id','pid']])).fillna(0).values>0
    print('\ncutoff',n,'team-games with snapshot',y.drop_duplicates(['game_id','team_id']).shape[0],'player-games with status',len(y))
    print(y.groupby('season').size().to_dict())
    t=y.groupby(['season','current_status']).played.agg(['size','mean']); 
    print('share that DID NOT play by status'); print((1-y.groupby('current_status').played.mean()).round(4), y.current_status.value_counts())
    print('Out precision by season',(1-y[y.current_status=='Out'].groupby('season').played.mean()).round(4).to_dict())
    res.append(y.set_index(['game_id','pid']).current_status.rename(n))
m=pd.concat(res,axis=1).fillna('not listed')
for n in ['tip-90','tip-60']:
    print('\nmidnight ->',n,'changed share',(m.midnight!=m[n]).mean().round(4)); print(pd.crosstab(m.midnight,m[n]))
