# Player model experiments

## Bottom line (test 2025, MAE)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| last10_mae | 4.6715 | 1.9356 | 1.3756 | 0.7425 | 0.5142 | 0.9188 | 0.9088 | 5.0416 |
| app17_mae | 4.6428 | 1.9315 | 1.3708 | 0.7352 | 0.5287 | 0.8979 | 1.0100 | 5.5995 |
| ridge_all_mae | 4.5372 | 1.8822 | 1.3427 | 0.7307 | 0.5250 | 0.8889 | 0.9028 | 4.7435 |
| lgb_l1_all | 4.4980 | 1.8557 | 1.3116 |  |  |  |  | 4.6421 |

Bias (predicted minus actual):

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| app17_bias | -0.0523 | 0.0229 | 0.0138 | -0.0303 | -0.0024 | -0.0104 | -0.0309 | 0.3479 |
| ridge_all_bias | -0.0355 | 0.0347 | 0.0226 | 0.0230 | 0.0210 | 0.0464 | 0.0158 | 0.1222 |
| lgb_l1_bias | -0.5481 | -0.2593 | -0.2557 |  |  |  |  | 0.2653 |

RMSE:

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| app17_rmse | 6.0560 | 2.5297 | 1.8580 | 0.9506 | 0.7381 | 1.1776 | 1.3496 | 7.0551 |
| ridge_all_rmse | 5.9156 | 2.4638 | 1.8149 | 0.9383 | 0.7245 | 1.1573 | 1.2370 | 6.1735 |
| lgb_l1_rmse | 5.9475 | 2.4796 | 1.8409 |  |  |  |  | 6.1262 |

## Protocol and data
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

## Folds, ridge alpha 1: absolute MAE

Fold A (2023)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| last10 | 4.6935 | 1.9311 | 1.3907 | 0.7000 | 0.5404 | 0.8956 | 0.8886 | 5.0471 |
| base | 4.6577 | 1.9289 | 1.3817 | 0.7014 | 0.5477 | 0.8883 | 0.9829 | 5.7765 |

Fold B (2024)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| last10 | 4.7202 | 1.9668 | 1.3769 | 0.7361 | 0.5204 | 0.9169 | 0.9152 | 5.0930 |
| base | 4.6869 | 1.9589 | 1.3711 | 0.7286 | 0.5313 | 0.8982 | 1.0007 | 5.8005 |

## Each group alone on top of base (mean of folds, delta vs base; negative is better)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| base+p1 | -0.0585 | -0.0341 | -0.0181 | -0.0109 | -0.0074 | -0.0128 | -0.0996 | -0.1734 |
| base+p2 | -0.0126 | -0.0035 | -0.0045 | -0.0035 | -0.0012 | -0.0024 | -0.0695 | -0.5361 |
| base+p3 | -0.0343 | -0.0115 | -0.0051 | -0.0076 | -0.0014 | -0.0015 | -0.0220 | -0.9338 |
| base+p4 | +0.0066 | -0.0034 | +0.0031 | -0.0047 | +0.0011 | -0.0034 | -0.0029 | -0.0238 |
| base+p5 | -0.0149 | -0.0037 | -0.0064 | -0.0026 | -0.0011 | -0.0060 | -0.0009 | -0.0622 |
| base+p6 | -0.0002 | -0.0040 | -0.0027 | -0.0032 | -0.0001 | +0.0001 | -0.0110 | -0.0380 |

## Cumulative (delta vs previous step)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| cum_p1 | -0.0585 | -0.0341 | -0.0181 | -0.0109 | -0.0074 | -0.0128 | -0.0996 | -0.1734 |
| cum_p2 | +0.0013 | -0.0001 | -0.0010 | -0.0016 | +0.0007 | -0.0011 | -0.0004 | -0.4352 |
| cum_p3 | -0.0116 | -0.0052 | -0.0018 | -0.0021 | +0.0002 | -0.0005 | +0.0016 | -0.3212 |
| cum_p4 | -0.0283 | -0.0078 | -0.0019 | -0.0027 | -0.0008 | -0.0010 | -0.0007 | -0.0005 |
| cum_p5 | -0.0072 | -0.0042 | -0.0021 | +0.0006 | +0.0013 | -0.0017 | +0.0014 | -0.0509 |
| cum_p6 | -0.0008 | -0.0007 | -0.0004 | -0.0001 | +0.0000 | +0.0001 | -0.0000 | -0.0011 |

Cumulative, per fold (delta vs base)

Fold A

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| cum_p1 | -0.0564 | -0.0322 | -0.0197 | -0.0131 | -0.0110 | -0.0108 | -0.1067 | -0.1879 |
| cum_p2 | -0.0573 | -0.0331 | -0.0213 | -0.0149 | -0.0108 | -0.0121 | -0.1068 | -0.6152 |
| cum_p3 | -0.0711 | -0.0393 | -0.0245 | -0.0177 | -0.0110 | -0.0128 | -0.1058 | -0.9296 |
| cum_p4 | -0.1086 | -0.0493 | -0.0294 | -0.0226 | -0.0160 | -0.0172 | -0.1111 | -0.9316 |
| cum_p5 | -0.1189 | -0.0562 | -0.0320 | -0.0216 | -0.0153 | -0.0208 | -0.1109 | -0.9861 |
| cum_p6 | -0.1204 | -0.0570 | -0.0323 | -0.0218 | -0.0155 | -0.0207 | -0.1109 | -0.9867 |

Fold B

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| cum_p1 | -0.0607 | -0.0360 | -0.0165 | -0.0086 | -0.0037 | -0.0148 | -0.0926 | -0.1589 |
| cum_p2 | -0.0571 | -0.0355 | -0.0169 | -0.0101 | -0.0026 | -0.0156 | -0.0933 | -0.6019 |
| cum_p3 | -0.0665 | -0.0395 | -0.0173 | -0.0114 | -0.0020 | -0.0160 | -0.0910 | -0.9299 |
| cum_p4 | -0.0856 | -0.0451 | -0.0161 | -0.0118 | +0.0015 | -0.0135 | -0.0871 | -0.9288 |
| cum_p5 | -0.0898 | -0.0465 | -0.0177 | -0.0116 | +0.0033 | -0.0133 | -0.0845 | -0.9762 |
| cum_p6 | -0.0899 | -0.0472 | -0.0182 | -0.0117 | +0.0036 | -0.0132 | -0.0845 | -0.9778 |

## Ridge alpha (all features, delta vs alpha 1, mean of folds)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| all_a10 | -0.0001 | -0.0000 | -0.0000 | -0.0000 | -0.0001 | -0.0001 | -0.0001 | -0.0001 |
| all_a100 | -0.0011 | -0.0003 | -0.0004 | -0.0001 | -0.0005 | -0.0005 | -0.0006 | -0.0007 |
| all_a1000 | -0.0032 | -0.0010 | -0.0015 | -0.0003 | -0.0017 | -0.0018 | -0.0023 | -0.0020 |

## Drop one group from all, start season, two-stage (ridge alpha 1000, delta vs all, mean of folds; positive means the change hurts)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| -p1 | +0.0398 | +0.0219 | +0.0169 | +0.0048 | +0.0036 | +0.0069 | +0.0280 | -0.0007 |
| -p2 | +0.0001 | -0.0007 | -0.0005 | -0.0002 | -0.0006 | -0.0001 | +0.0007 | -0.0017 |
| -p3 | +0.0150 | +0.0063 | +0.0027 | +0.0013 | +0.0008 | +0.0010 | -0.0002 | +0.3007 |
| -p4 | +0.0189 | +0.0063 | -0.0011 | +0.0005 | -0.0012 | +0.0010 | +0.0001 | +0.0009 |
| -p5 | +0.0119 | +0.0050 | +0.0031 | -0.0002 | -0.0006 | +0.0025 | -0.0007 | +0.0529 |
| -p6 | +0.0008 | +0.0011 | +0.0001 | +0.0002 | +0.0001 | -0.0001 | -0.0003 | +0.0012 |
| from2015 | +0.0044 | -0.0022 | +0.0015 | -0.0005 | -0.0020 | -0.0002 | -0.0004 | -0.0043 |
| from2010 | +0.0089 | +0.0011 | +0.0012 | +0.0001 | +0.0003 | -0.0011 | -0.0004 | -0.0020 |
| two_stage | +0.0158 | +0.0035 | +0.0066 | +0.0033 | +0.0003 | +0.0032 | -0.0000 |  |

## p8 models, fold A only (all features; ridge_all here is alpha 100)

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| ridge_all | 4.5381 | 1.8722 | 1.3490 | 0.6795 | 0.5318 | 0.8672 | 0.8718 | 4.7900 |
| two_ridge | 4.5544 | 1.8759 | 1.3503 | 0.6848 | 0.5324 | 0.8691 | 0.8718 |  |
| poisson_glm | 4.6262 | 1.9025 | 1.3738 | 0.6893 | 0.5422 | 0.8756 | 0.8948 | 4.9718 |
| lgb_l2 | 4.5603 | 1.8758 | 1.3535 | 0.6857 | 0.5349 | 0.8734 | 0.8716 | 4.7357 |

LightGBM L2: 600 rounds, lr 0.03, 31 leaves. Poisson GLM (alpha 0.01) did not converge in 300 iterations.

## LightGBM L1 (150 rounds, lr 0.08, 31 leaves) against ridge, fold B and test

| | foldB_l1 | foldB_ridge | test_l1 | test_rmse | test_bias |
|---|---|---|---|---|---|
| pts | 4.5477 | 4.5851 | 4.4980 | 5.9475 | -0.5481 |
| min | 4.6976 | 4.8162 | 4.6421 | 6.1262 | 0.2653 |
| reb | 1.8897 | 1.9087 | 1.8557 | 2.4796 | -0.2593 |
| ast | 1.3157 | 1.3505 | 1.3116 | 1.8409 | -0.2557 |

## 80% ranges (ridge all, residual 10/90% quantiles per prediction decile from the previous season)

cov2024 calibrated on 2023, cov2025 calibrated on 2024. Width = mean hi - lo.

| | pts | reb | ast | stl | blk | tov | tpm | min |
|---|---|---|---|---|---|---|---|---|
| cov2024 | 0.795 | 0.793 | 0.800 | 0.792 | 0.812 | 0.803 | 0.799 | 0.799 |
| width2024 | 14.296 | 5.940 | 4.269 | 1.946 | 1.589 | 2.623 | 2.769 | 15.134 |
| cov2025 | 0.801 | 0.807 | 0.796 | 0.805 | 0.796 | 0.801 | 0.800 | 0.810 |
| width2025 | 14.468 | 6.018 | 4.107 | 2.088 | 1.379 | 2.702 | 2.722 | 15.386 |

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
- blk, stl: MAE rewards predicting near 0 (last-10 beats ridge on blk MAE; fold RMSE was not compared). Judge these with RMSE.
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
