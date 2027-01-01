import pandas as pd,json
F=json.load(open('groups.json')); T=['pts','reb','ast','stl','blk','tov','tpm','min']
def md(d,f='{:.4f}'):
    s='| | '+' | '.join(d.columns)+' |\n|'+'---|'*(len(d.columns)+1)+'\n'
    for i,r in d.iterrows(): s+=f'| {i} | '+' | '.join('' if pd.isna(v) else f.format(v) for v in r)+' |\n'
    return s
r=pd.read_csv('ridge_folds.csv',index_col=[0,1])[T]; a=r.loc[2023]; b=r.loc[2024]; m=(a+b)/2
keys=lambda p:[k for k in m.index if k.startswith(p)]
d=lambda df,ks,ref:(df.loc[ks]-df.loc[ref])
k=pd.read_csv('ridge_a1000.csv',index_col=[0,1])[T]; km=(k.loc[2023]+k.loc[2024])/2
mm=pd.read_csv('models.csv'); mm=mm[mm.val==2023].pivot(index='model',columns='target',values='mae')[T]
t=pd.read_csv('test2025.csv',index_col=0).T[T]
l=pd.read_csv('l1.csv',index_col=0)
c=pd.read_csv('coverage.csv',index_col=0).T[T]
defs='''## Protocol and data
- Player-games with minutes > 0 and at least 5 earlier games this season. Regular season. 2026 never loaded into features.
- Fold A: train 2019-2022, validate 2023. Fold B: train 2019-2023, validate 2024. Test 2025 (train 2019-2024), scored once.
- Imputation: train mean, then standard scaling. History = the player's earlier games (one game per day, shifted by 1).
- Baseline reproduction (ridge alpha 1, 17 features): train 2019-23 gives pts 4.6421, reb 1.9315, ast 1.3708; train 2019-24 gives 4.6428 / 1.9315 / 1.3708. Last-10: 4.6715 / 1.9356 / 1.3756. Matches the app (4.641 / 1.931 / 1.371 within 0.002).
- Code: feat.py (features), common.py, exp1.py (ablation), exp2.py (models), exp3.py (alpha 1000, start season, two-stage), final.py (test).

## Feature definitions
Stats: pts, reb, ast, stl, blk, tov, fga, tpm, tpa, fta, pf, min. lK = mean of last K earlier games of the season. eH = exponentially weighted mean, halflife H games, within season.
- base (17, app): home; hist = games this season (capped 10); rest_days (capped 30); l5 and l10 of pts, reb, ast, stl, blk, tov, fga.
- p1: for pts, reb, ast, stl, blk, tov, fga, tpm, tpa, fta: e3, e10, season mean, previous-season mean shrunk to that season league mean (weight n/(n+20); league mean if no previous season), trend = e3 - season mean. Plus n_games (uncapped), prev_games.
- p2: l10 and e4 of usage%, assist%, rebound%, off and def rebound%, true shooting%, PIE, share of team FGA, points, assists, rebounds, 3PA, turnovers, steals, blocks (percentTeam*), per-minute fga, fta, pts, reb, ast, stl, blk, tov, tpm, chances (fga+0.44fta+tov+ast), and 3PA/FGA.
- p3: l3, l5, l10 of minutes, starter flag (non-blank startingPosition, lagged), fouls; last-game minutes and starter; season mean, e3, std over l10 of minutes; previous-season mean minutes; days since last game (cap 200); team games missed since last game; new_team; games since return from a 3+ game absence (cap 20, 99 capped to 20 if never); back-to-back; days since third previous game.
- p4: opponent allowed per 36 minutes of the player position group (guard if Players.guard, else center if center, else forward), pts/reb/ast/stl/blk/tov/tpm, mean of opponent's last 20 games (min 3), raw and minus league-to-date mean; opponent last-15 defensive rating, offensive rating, pace, opponent eFG%, rebound%, opponent turnover%.
- p5: own team last-15 pace, offensive rating, points, assists, rebounds; Elo diff from the player side (K=20, home +70, 25% regression each season) and its absolute value; injuries: latest report for that game and team with report_datetime before 00:00 of game day (timestamps taken as US Eastern): sum of l10 minutes, pts, ast, reb, usage x minutes of teammates listed Out (last appearance this season for this team); same for those who played within the last 3 team games; Out minutes per position group and same group as the player; has_report; player's own status Questionable/Doubtful/Probable/Out.
- p6: age, height, weight, draft number (61 if undrafted), years since fromYear, position group.
'''
o='# Player model experiments\n\n'
o+='## Bottom line (test 2025, MAE)\n\n'
x=t.loc[['last10_mae','app17_mae','ridge_all_mae']].copy(); x.loc['lgb_l1_all']=l.test_l1.reindex(T); o+=md(x)
o+='\nBias (predicted minus actual):\n\n'; y=t.loc[['app17_bias','ridge_all_bias']].copy(); y.loc['lgb_l1_bias']=l.test_bias.reindex(T); o+=md(y)
o+='\nRMSE:\n\n'; y=t.loc[['app17_rmse','ridge_all_rmse']].copy(); y.loc['lgb_l1_rmse']=l.test_rmse.reindex(T); o+=md(y)
o+='\n'+defs
o+='\n## Folds, ridge alpha 1: absolute MAE\n\nFold A (2023)\n\n'+md(a.loc[['last10','base']])+'\nFold B (2024)\n\n'+md(b.loc[['last10','base']])
o+='\n## Each group alone on top of base (mean of folds, delta vs base; negative is better)\n\n'+md(d(m,keys('base+'),'base'),'{:+.4f}')
o+='\n## Cumulative (delta vs previous step)\n\n'; cs=['base']+keys('cum_'); o+=md(m.loc[cs].diff().iloc[1:],'{:+.4f}')
o+='\nCumulative, per fold (delta vs base)\n\nFold A\n\n'+md(d(a,keys('cum_'),'base'),'{:+.4f}')+'\nFold B\n\n'+md(d(b,keys('cum_'),'base'),'{:+.4f}')
o+='\n## Ridge alpha (all features, delta vs alpha 1, mean of folds)\n\n'+md(d(m,keys('all_a'),'cum_p6'),'{:+.4f}')
o+='\n## Drop one group from all, start season, two-stage (ridge alpha 1000, delta vs all, mean of folds; positive means the change hurts)\n\n'+md(d(km,[i for i in km.index if i!='all'],'all'),'{:+.4f}')
o+='\n## p8 models, fold A only (all features; ridge_all here is alpha 100)\n\n'+md(mm.reindex([i for i in ['ridge_all','two_ridge','poisson_glm','lgb_l2'] if i in mm.index]))
o+='\nLightGBM L2: 600 rounds, lr 0.03, 31 leaves. Poisson GLM (alpha 0.01) did not converge in 300 iterations.\n'
o+='\n## LightGBM L1 (150 rounds, lr 0.08, 31 leaves) against ridge, fold B and test\n\n'+md(l)
o+='\n## 80% ranges (ridge all, residual 10/90% quantiles per prediction decile from the previous season)\n\ncov2024 calibrated on 2023, cov2025 calibrated on 2024. Width = mean hi - lo.\n\n'+md(c,'{:.3f}')
o+='''
## Recommended set per target
| target | features | model |
|---|---|---|
| pts, reb, ast, min | base + p1, p3, p4, p5 (p2 and p6 optional, delta about 0.001) | ridge alpha 1000 if the app needs the mean; LightGBM L1 (median) if only MAE counts |
| stl, tov | same | ridge alpha 1000 (LightGBM L1 not tested) |
| blk | base + p1, p3 (p2, p4, p5 add nothing: -0.001) | ridge alpha 1000 |
| tpm | base + p1 (tpm history is essential; other groups add under 0.001) | ridge alpha 1000 |

The test run used all groups for every target (the per-target pruning is from folds only and was not scored on 2025).

## Caveats
- LightGBM L1 wins MAE partly because it predicts the median: bias -0.55 pts, -0.26 reb and ast. Sums used by the planner and expected values would be too low. It was selected on fold B only (no fold A L1 run, time limit).
- blk, stl: MAE rewards predicting near 0 (last-10 beats ridge on blk MAE while ridge wins RMSE folds were not compared). Judge these with RMSE.
- Injury timestamps assumed US Eastern. Reports exist from 2018-12, so 2019+ training is covered.

## What did not help
- p2 advanced stats on top of p1+p3 (drop cost 0.000 to 0.001; alone it helps minutes a lot because it carries minutes information).
- p6 bio (0.000 to 0.001).
- Two-stage minutes x rate (ridge): worse than direct (pts +0.016, ast +0.007).
- Poisson GLM: worse than ridge on every target in fold A.
- LightGBM L2: worse than ridge for pts, reb, ast, stl, blk, tov; better for minutes (4.74 vs 4.79).
- Training from 2010 or 2015: within +-0.009 of 2019; 2010 is worse for pts (+0.009). Keep 2019 (ridge; not tested for LightGBM).

## Not run (30 minute limit, shared machine under load)
LightGBM quantile regression, LightGBM Poisson, two-stage LightGBM, LightGBM p9, LightGBM L1 for stl, blk, tov, tpm and on fold A, group ablation with LightGBM.
'''
o=o.replace(' while ridge wins RMSE folds were not compared','; fold RMSE was not compared').replace('-','-').replace('-','-')
open('RESULTS.md','w').write(o)
