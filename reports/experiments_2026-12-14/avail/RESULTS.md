# Availability model experiments

## Summary (play = minutes > 0, test season 2025, log loss / AUC)

| Model | mid (D 00:00 ET) | tip-90 | tip-60 |
|---|---|---|---|
| App 9 features (logistic, no report) | 0.434 / 0.871 | same | same |
| App 9 + team-game history (19, logistic) | 0.385 / 0.893 | same | same |
| Recommended 30 features (logistic) | 0.318 / 0.928 | 0.228 / 0.963 | 0.213 / 0.967 |
| 67 features (logistic, best on val) | 0.314 / 0.930 | 0.225 / 0.964 | 0.210 / 0.968 |
| All 68 features (LightGBM, comparison) | 0.281 / 0.944 | 0.204 / 0.970 | 0.193 / 0.974 |

No report, all other features, LightGBM: 0.367 / 0.906.

## Definitions

- Season = start year. Regular season only. 2026 never used.
- Cutoffs: `mid` = before 00:00 US Eastern of game day. `t90`, `t60` = 90 / 60 minutes before tip (tip = gameDateTimeEst).
- Report at a cutoff: for each (game, team), the latest report_datetime <= cutoff. A player absent from it is "not listed".
- Population (same for all cutoffs): players whose last appearance was for this team, within 30 days, plus players on the team's report at `mid`. Team openers (no team game in 30 days) and games with no report at t60 are dropped. Adding only `mid` listed players keeps the set strictly pregame for every cutoff.
- Targets: played (minutes > 0; no box row = 0), p20 (minutes >= 20), start (startingPosition set). Season 2021 has no starter data, so it is left out of start training.
- Team-game history: share played, minutes, 20+ share, starts and missed streak over the team's last games, counting games where the player has no box row (the app's listed-games history misses these).
- change: status rank now minus previous team game, minus `mid` status, the previous_status field, previous game rank. days: consecutive team games listed / Out.
- Protocol: fold A train 2018..2022 val 2023, fold B train 2018..2023 val 2024, select by mean log loss. 2025 run once per selected model (train 2018..2024). 2018 is partial (reports from 2018-12-17).

## Population
```
rows 295681 team-games 17907 appearances covered 0.9857 listed-only share 0.0806
        played    p20  start  recent      n
season                                     
2018     0.658  0.416  0.316   0.926  24824
2019     0.653  0.414  0.316   0.907  32570
2020     0.650  0.408  0.311   0.945  34080
2021     0.611  0.384  0.000   0.917  41038
2022     0.639  0.401  0.310   0.924  39205
2023     0.615  0.378  0.294   0.917  41236
2024     0.616  0.380  0.292   0.914  41340
2025     0.627  0.388  0.293   0.909  41388
```
Covers 98.6% of actual appearances. The base rate is 0.63 (the app box population is about 0.8), so log loss is not comparable with the app's 0.338.

## Audit
```
AUDIT person_id match rate (rows with name+status)
season
2018    0.9785
2019    0.9716
2020    0.9985
2021    0.9804
2022    0.9923
2023    0.9836
2024    0.9855
2025    0.9909
Name: person_id, dtype: float64
match_method
exact     0.9588
roster    0.0283
league    0.0117
family    0.0011
Name: proportion, dtype: float64
regular season games vs with any report
        games  with_report      first
season                               
2018     1230          788 2018-12-17
2019     1059         1058 2019-10-22
2020     1080         1080 2020-12-22
2021     1230         1230 2021-10-19
2022     1230         1230 2022-10-18
2023     1230         1229 2023-10-24
2024     1226         1226 2024-10-22
2025     1230         1230 2025-10-21
median (last snapshot - tip) hours by tip hour
     count  median
tip               
12      25     9.5
13      74     7.5
14      26     7.0
15     219     5.5
16      18     5.5
17      85     4.5
18     272     2.5
19    2317     2.5
20    1589     1.5
21     562     0.5
22     943    -0.5
23      15    -0.5

cutoff midnight team-games with snapshot 14683 player-games with status 68412
{2018: 4857, 2019: 7784, 2020: 6179, 2021: 9525, 2022: 8956, 2023: 9869, 2024: 10664, 2025: 10578}
share that DID NOT play by status
current_status
Available       0.2050
Doubtful        0.9375
Out             0.9886
Probable        0.1342
Questionable    0.5038
Name: played, dtype: float64 current_status
Out             49846
Questionable    11453
Probable         4233
Doubtful         1841
Available        1039
Name: count, dtype: int64
Out precision by season {2018: 0.9843, 2019: 0.9835, 2020: 0.9931, 2021: 0.9854, 2022: 0.9844, 2023: 0.9917, 2024: 0.9892, 2025: 0.9955}

cutoff tip-90 team-games with snapshot 17903 player-games with status 87517
{2018: 6208, 2019: 9583, 2020: 8483, 2021: 12120, 2022: 11278, 2023: 12549, 2024: 13696, 2025: 13600}
share that DID NOT play by status
current_status
Available       0.2254
Doubtful        0.9790
Out             0.9985
Probable        0.0963
Questionable    0.5005
Name: played, dtype: float64 current_status
Out             65720
Questionable    10307
Available        5755
Probable         4164
Doubtful         1571
Name: count, dtype: int64
Out precision by season {2018: 0.9971, 2019: 0.9968, 2020: 0.9992, 2021: 0.9984, 2022: 0.9982, 2023: 0.999, 2024: 0.9987, 2025: 0.9997}

cutoff tip-60 team-games with snapshot 17911 player-games with status 87806
{2018: 6211, 2019: 9605, 2020: 8485, 2021: 12170, 2022: 11311, 2023: 12585, 2024: 13753, 2025: 13686}
share that DID NOT play by status
current_status
Available       0.1952
Doubtful        0.9786
Out             0.9988
Probable        0.0998
Questionable    0.4910
Name: played, dtype: float64 current_status
Out             67322
Questionable     8175
Available        7765
Probable         3328
Doubtful         1216
Name: count, dtype: int64
Out precision by season {2018: 0.9971, 2019: 0.9969, 2020: 0.9992, 2021: 0.9992, 2022: 0.9983, 2023: 0.9994, 2024: 0.9988, 2025: 0.9998}

midnight -> tip-90 changed share 0.3103
tip-90        Available  Doubtful    Out  Probable  Questionable  not listed
midnight                                                                    
Available           981         1     26         5            16          10
Doubtful             39       976    725        12            89           0
Out                1025         7  48579        14            88         133
Probable           1205        21     87      2791           129           0
Questionable       1802       144   2024       445          7036           2
not listed          703       422  14279       897          2949         308

midnight -> tip-60 changed share 0.3395
tip-60        Available  Doubtful    Out  Probable  Questionable  not listed
midnight                                                                    
Available           983         1     32         3            10          10
Doubtful             57       768    931         9            76           0
Out                1074         6  48537        12            68         149
Probable           1741        18    123      2247           104           0
Questionable       2760        99   2696       326          5570           2
not listed         1150       324  15003       731          2347           3
```
### Reading of the audit
- Coverage: all regular season games have a report from 2019 on (one game missing in 2023). 2018 has 788 of 1230.
- person_id match: 97.2% to 99.9% of named rows with a status. Rows with NaN match_method are mostly "NOT YET SUBMITTED".
- Snapshots: 2018 to 2020 have only 13h, 17h, 20h reports; from 2021 about hourly; 2025 every 15 minutes. All are dated D-1 or D. Median gap from last pre-tip snapshot to tip: about 2 h (2018 to 2020), 30 min or less (2021 on).
- Time zone: consistent with US Eastern. game_time equals tip time in box data for almost all rows, reports are dated D-1 or D only, and games leave the list at about the same clock time (~21:30) whatever the tip hour. This is inferred, not documented in the data. 11% to 16% of rows are stamped after tip; the cutoffs exclude them.
- Later cutoff: team-games with a snapshot go from 14,683 (mid) to 17,903 (t90, +22%), player-statuses from 68,412 to 87,517 (+28%). About 31% of statuses differ between mid and t90 (34% at t60). t60 adds little over t90.
- "Out" precision (did not play): mid 98.9%, t90 99.85%, t60 99.88%. Questionable is a coin flip at every cutoff.

## Leakage notes
- Histories and team records update only after a whole day. Report features use only snapshots at or before the cutoff.
- report_datetime is the report's nominal time from sportsdataverse. If a file was revised later under the same stamp, that cannot be detected.
- tip time is the final one; a rescheduled tip would shift t60/t90 slightly.
- Position flags and height come from the static Players table (small hindsight risk, no measured effect).
- p20 and start use the same features; nothing from the game itself.
- The 30-feature logistic is the validation row "cum +change". Its 2025 score was computed after the other 2025 results were seen (no choice was changed by them).
- Logistic C=0.3 and LightGBM parameters were fixed, not tuned. Logistic stopped at 600 iterations, tol 1e-3.

## Feature group effects (validation, mean log loss)
- status is the big gain. Team-game history is second (and dominates for start: dropping it moves 0.158 to 0.241 at t60).
- change helps at t90/t60 (0.256 to 0.249 at t90), nothing at mid.
- reason, days, age, workload, position, month: under 0.001 each once status and history are in. tank: about 0.001.
- Drop-one for status looks small (0.238 to 0.245) only because reason, change and days also encode the status.

## Target played: validation (llA=2023, llB=2024)
```
                                           llA     llB      ll     auc   brier    nf
app9                                    0.4210  0.4436  0.4323  0.8774  0.1330   9.0
app9+teamgames                          0.3679  0.3925  0.3802  0.8987  0.1174  19.0
mid: app9+status                        0.3411  0.3487  0.3449  0.9225  0.1067  16.0
mid: cum +status                        0.3186  0.3290  0.3238  0.9276  0.1007  26.0
mid: cum +change                        0.3186  0.3291  0.3238  0.9275  0.1007  30.0
mid: cum +reason                        0.3212  0.3276  0.3244  0.9271  0.1017  49.0
mid: cum +days                          0.3209  0.3261  0.3235  0.9277  0.1013  54.0
mid: cum +age                           0.3207  0.3255  0.3231  0.9279  0.1011  55.0
mid: cum +workload                      0.3213  0.3253  0.3233  0.9277  0.1013  58.0
mid: cum +position                      0.3213  0.3255  0.3234  0.9277  0.1013  62.0
mid: cum +tank                          0.3204  0.3242  0.3223  0.9283  0.1010  67.0
mid: cum +month                         0.3207  0.3244  0.3225  0.9283  0.1011  68.0
mid: all lgbm                           0.2875  0.2950  0.2913  0.9414  0.0909  68.0
t90: app9+status                        0.2694  0.2663  0.2679  0.9525  0.0848  16.0
t90: cum +status                        0.2551  0.2564  0.2557  0.9548  0.0814  26.0
t90: cum +change                        0.2487  0.2495  0.2491  0.9572  0.0795  30.0
t90: cum +reason                        0.2490  0.2495  0.2492  0.9572  0.0794  49.0
t90: cum +days                          0.2494  0.2490  0.2492  0.9570  0.0793  54.0
t90: cum +age                           0.2494  0.2485  0.2490  0.9571  0.0792  55.0
t90: cum +workload                      0.2491  0.2487  0.2489  0.9573  0.0791  58.0
t90: cum +position                      0.2489  0.2487  0.2488  0.9574  0.0791  62.0
t90: cum +tank                          0.2483  0.2470  0.2477  0.9577  0.0789  67.0
t90: cum +month                         0.2482  0.2472  0.2477  0.9577  0.0789  68.0
t90: all lgbm                           0.2270  0.2248  0.2259  0.9643  0.0722  68.0
t60: app9+status                        0.2613  0.2565  0.2589  0.9553  0.0819  16.0
t60: cum +status                        0.2450  0.2452  0.2451  0.9582  0.0780  26.0
t60: cum +change                        0.2399  0.2394  0.2397  0.9602  0.0764  30.0
t60: cum +reason                        0.2398  0.2394  0.2396  0.9602  0.0763  49.0
t60: cum +days                          0.2406  0.2390  0.2398  0.9600  0.0763  54.0
t60: cum +age                           0.2407  0.2385  0.2396  0.9601  0.0761  55.0
t60: cum +workload                      0.2405  0.2385  0.2395  0.9602  0.0761  58.0
t60: cum +position                      0.2403  0.2389  0.2396  0.9603  0.0761  62.0
t60: cum +tank                          0.2392  0.2371  0.2381  0.9607  0.0758  67.0
t60: cum +month                         0.2394  0.2371  0.2383  0.9607  0.0758  68.0
t60: all lgbm                           0.2200  0.2164  0.2182  0.9667  0.0697  68.0
drop status (t60)                       0.2466  0.2438  0.2452  0.9592  0.0780  61.0
drop change (t60)                       0.2449  0.2410  0.2430  0.9590  0.0771  64.0
drop reason (t60)                       0.2392  0.2374  0.2383  0.9607  0.0758  49.0
drop days (t60)                         0.2394  0.2374  0.2384  0.9609  0.0759  63.0
drop age (t60)                          0.2396  0.2377  0.2387  0.9605  0.0760  67.0
drop workload (t60)                     0.2394  0.2372  0.2383  0.9607  0.0758  65.0
drop position (t60)                     0.2395  0.2371  0.2383  0.9606  0.0759  64.0
drop tank (t60)                         0.2400  0.2384  0.2392  0.9603  0.0761  63.0
drop month (t60)                        0.2392  0.2371  0.2381  0.9607  0.0758  67.0
drop teamgames (t60)                    0.2468  0.2431  0.2450  0.9587  0.0778  58.0
drop app9 (t60)                         0.2479  0.2436  0.2458  0.9578  0.0783  59.0
mid: app9+teamgames+status+reason+days  0.3214  0.3262  0.3238  0.9275  0.1014  50.0
t60: app9+teamgames+status+reason+days  0.2458  0.2433  0.2445  0.9583  0.0776  50.0
no report: all lgbm                     0.3513  0.3751  0.3632  0.9093  0.1121  33.0
```
### Target played: test 2025
```
                         ll     auc   brier     acc        n       ntr    base
app9                 0.4343  0.8708  0.1347  0.8091  41388.0  254293.0  0.6272
app9+teamgames       0.3852  0.8934  0.1193  0.8322  41388.0  254293.0  0.6272
no report: all lgbm  0.3670  0.9059  0.1136  0.8422  41388.0  254293.0  0.6272
mid: cum +tank       0.3137  0.9302  0.0987  0.8572  41388.0  254293.0  0.6272
mid: all lgbm        0.2813  0.9438  0.0882  0.8710  41388.0  254293.0  0.6272
t90: cum +tank       0.2249  0.9642  0.0712  0.8933  41388.0  254293.0  0.6272
t90: all lgbm        0.2043  0.9702  0.0647  0.9036  41388.0  254293.0  0.6272
t60: cum +tank       0.2103  0.9683  0.0663  0.9010  41388.0  254293.0  0.6272
t60: all lgbm        0.1925  0.9735  0.0608  0.9093  41388.0  254293.0  0.6272
```

## Target p20: validation (llA=2023, llB=2024)
```
                                           llA     llB      ll     auc   brier    nf
app9                                    0.3499  0.3811  0.3655  0.9125  0.1144   9.0
app9+teamgames                          0.3199  0.3522  0.3360  0.9253  0.1038  19.0
mid: app9+status                        0.3095  0.3321  0.3208  0.9327  0.1006  16.0
mid: cum +status                        0.2945  0.3177  0.3061  0.9386  0.0950  26.0
mid: cum +change                        0.2944  0.3180  0.3062  0.9386  0.0950  30.0
mid: cum +reason                        0.2945  0.3178  0.3061  0.9386  0.0950  49.0
mid: cum +days                          0.2937  0.3167  0.3052  0.9391  0.0946  54.0
mid: cum +age                           0.2935  0.3165  0.3050  0.9391  0.0946  55.0
mid: cum +workload                      0.2935  0.3161  0.3048  0.9392  0.0944  58.0
mid: cum +position                      0.2935  0.3161  0.3048  0.9392  0.0944  62.0
mid: cum +tank                          0.2936  0.3158  0.3047  0.9393  0.0944  67.0
mid: cum +month                         0.2935  0.3157  0.3046  0.9393  0.0944  68.0
mid: all lgbm                           0.2772  0.2974  0.2873  0.9461  0.0896  68.0
t90: app9+status                        0.2715  0.2883  0.2799  0.9492  0.0875  16.0
t90: cum +status                        0.2610  0.2784  0.2697  0.9528  0.0835  26.0
t90: cum +change                        0.2575  0.2755  0.2665  0.9539  0.0824  30.0
t90: cum +reason                        0.2576  0.2756  0.2666  0.9539  0.0824  49.0
t90: cum +days                          0.2574  0.2759  0.2666  0.9539  0.0823  54.0
t90: cum +age                           0.2573  0.2757  0.2665  0.9539  0.0823  55.0
t90: cum +workload                      0.2573  0.2757  0.2665  0.9539  0.0823  58.0
t90: cum +position                      0.2573  0.2755  0.2664  0.9539  0.0823  62.0
t90: cum +tank                          0.2574  0.2754  0.2664  0.9540  0.0823  67.0
t90: cum +month                         0.2570  0.2750  0.2660  0.9541  0.0821  68.0
t90: all lgbm                           0.2469  0.2592  0.2531  0.9584  0.0786  68.0
t60: app9+status                        0.2658  0.2831  0.2744  0.9513  0.0856  16.0
t60: cum +status                        0.2548  0.2725  0.2636  0.9549  0.0814  26.0
t60: cum +change                        0.2518  0.2696  0.2607  0.9559  0.0804  30.0
t60: cum +reason                        0.2519  0.2698  0.2609  0.9559  0.0805  49.0
t60: cum +days                          0.2517  0.2700  0.2608  0.9559  0.0804  54.0
t60: cum +age                           0.2516  0.2699  0.2608  0.9559  0.0804  55.0
t60: cum +workload                      0.2517  0.2697  0.2607  0.9559  0.0804  58.0
t60: cum +position                      0.2518  0.2697  0.2607  0.9559  0.0804  62.0
t60: cum +tank                          0.2516  0.2695  0.2606  0.9560  0.0803  67.0
t60: cum +month                         0.2517  0.2691  0.2604  0.9560  0.0803  68.0
t60: all lgbm                           0.2421  0.2545  0.2483  0.9600  0.0770  68.0
drop status (t60)                       0.2578  0.2765  0.2671  0.9536  0.0819  61.0
drop change (t60)                       0.2546  0.2724  0.2635  0.9551  0.0812  64.0
drop reason (t60)                       0.2515  0.2689  0.2602  0.9561  0.0803  49.0
drop days (t60)                         0.2518  0.2689  0.2604  0.9560  0.0803  63.0
drop age (t60)                          0.2518  0.2691  0.2605  0.9560  0.0803  67.0
drop workload (t60)                     0.2517  0.2692  0.2605  0.9560  0.0803  65.0
drop position (t60)                     0.2518  0.2691  0.2605  0.9560  0.0803  64.0
drop tank (t60)                         0.2518  0.2697  0.2608  0.9559  0.0804  63.0
drop month (t60)                        0.2516  0.2695  0.2606  0.9560  0.0803  67.0
drop teamgames (t60)                    0.2605  0.2764  0.2685  0.9533  0.0832  58.0
drop app9 (t60)                         0.2611  0.2785  0.2698  0.9528  0.0828  59.0
mid: app9+teamgames+status+reason+days  0.2939  0.3166  0.3053  0.9390  0.0946  50.0
t60: app9+teamgames+status+reason+days  0.2548  0.2730  0.2639  0.9549  0.0814  50.0
no report: all lgbm                     0.3107  0.3395  0.3251  0.9302  0.1011  33.0
```
### Target p20: test 2025
```
                         ll     auc   brier     acc        n       ntr    base
app9                 0.3990  0.8976  0.1253  0.8244  41388.0  254293.0  0.3878
app9+teamgames       0.3663  0.9118  0.1147  0.8408  41388.0  254293.0  0.3878
no report: all lgbm  0.3548  0.9174  0.1116  0.8440  41388.0  254293.0  0.3878
mid: cum +month      0.3276  0.9297  0.1032  0.8544  41388.0  254293.0  0.3878
mid: all lgbm        0.3086  0.9379  0.0974  0.8618  41388.0  254293.0  0.3878
t90: cum +month      0.2810  0.9488  0.0876  0.8778  41388.0  254293.0  0.3878
t90: all lgbm        0.2665  0.9540  0.0833  0.8824  41388.0  254293.0  0.3878
t60: cum +month      0.2740  0.9514  0.0852  0.8810  41388.0  254293.0  0.3878
t60: all lgbm        0.2602  0.9562  0.0811  0.8865  41388.0  254293.0  0.3878
```

## Target start: validation (llA=2023, llB=2024)
```
                                           llA     llB      ll     auc   brier    nf
app9                                    0.3001  0.3321  0.3161  0.9250  0.0986   9.0
app9+teamgames                          0.2070  0.2448  0.2259  0.9575  0.0635  19.0
mid: app9+status                        0.2719  0.2978  0.2849  0.9393  0.0890  16.0
mid: cum +status                        0.1850  0.2147  0.1999  0.9668  0.0560  26.0
mid: cum +change                        0.1850  0.2149  0.1999  0.9668  0.0560  30.0
mid: cum +reason                        0.1852  0.2149  0.2000  0.9666  0.0560  49.0
mid: cum +days                          0.1848  0.2140  0.1994  0.9667  0.0558  54.0
mid: cum +age                           0.1847  0.2142  0.1994  0.9666  0.0558  55.0
mid: cum +workload                      0.1839  0.2139  0.1989  0.9669  0.0557  58.0
mid: cum +position                      0.1840  0.2132  0.1986  0.9671  0.0557  62.0
mid: cum +tank                          0.1840  0.2134  0.1987  0.9671  0.0557  67.0
mid: cum +month                         0.1838  0.2132  0.1985  0.9671  0.0557  68.0
mid: all lgbm                           0.1673  0.1947  0.1810  0.9734  0.0511  68.0
t90: app9+status                        0.2434  0.2675  0.2555  0.9518  0.0795  16.0
t90: cum +status                        0.1541  0.1808  0.1674  0.9762  0.0468  26.0
t90: cum +change                        0.1507  0.1775  0.1641  0.9772  0.0458  30.0
t90: cum +reason                        0.1505  0.1775  0.1640  0.9773  0.0458  49.0
t90: cum +days                          0.1503  0.1777  0.1640  0.9772  0.0458  54.0
t90: cum +age                           0.1503  0.1777  0.1640  0.9772  0.0458  55.0
t90: cum +workload                      0.1503  0.1778  0.1641  0.9771  0.0458  58.0
t90: cum +position                      0.1500  0.1774  0.1637  0.9773  0.0457  62.0
t90: cum +tank                          0.1500  0.1771  0.1635  0.9774  0.0457  67.0
t90: cum +month                         0.1501  0.1771  0.1636  0.9773  0.0457  68.0
t90: all lgbm                           0.1384  0.1608  0.1496  0.9809  0.0419  68.0
t60: app9+status                        0.2386  0.2628  0.2507  0.9536  0.0779  16.0
t60: cum +status                        0.1477  0.1739  0.1608  0.9778  0.0447  26.0
t60: cum +change                        0.1448  0.1713  0.1581  0.9787  0.0440  30.0
t60: cum +reason                        0.1448  0.1714  0.1581  0.9787  0.0440  49.0
t60: cum +days                          0.1446  0.1715  0.1580  0.9787  0.0440  54.0
t60: cum +age                           0.1445  0.1716  0.1581  0.9787  0.0440  55.0
t60: cum +workload                      0.1447  0.1717  0.1582  0.9786  0.0440  58.0
t60: cum +position                      0.1443  0.1713  0.1578  0.9788  0.0439  62.0
t60: cum +tank                          0.1442  0.1709  0.1576  0.9789  0.0439  67.0
t60: cum +month                         0.1443  0.1708  0.1576  0.9788  0.0438  68.0
t60: all lgbm                           0.1340  0.1560  0.1450  0.9820  0.0405  68.0
drop status (t60)                       0.1485  0.1762  0.1624  0.9765  0.0448  61.0
drop change (t60)                       0.1469  0.1732  0.1601  0.9781  0.0446  64.0
drop reason (t60)                       0.1443  0.1707  0.1575  0.9789  0.0438  49.0
drop days (t60)                         0.1447  0.1708  0.1577  0.9788  0.0439  63.0
drop age (t60)                          0.1441  0.1707  0.1574  0.9789  0.0438  67.0
drop workload (t60)                     0.1442  0.1706  0.1574  0.9789  0.0438  65.0
drop position (t60)                     0.1446  0.1713  0.1580  0.9787  0.0439  64.0
drop tank (t60)                         0.1444  0.1713  0.1578  0.9788  0.0439  63.0
drop month (t60)                        0.1442  0.1709  0.1576  0.9789  0.0439  67.0
drop teamgames (t60)                    0.2286  0.2533  0.2409  0.9571  0.0746  58.0
drop app9 (t60)                         0.1510  0.1777  0.1643  0.9763  0.0453  59.0
mid: app9+teamgames+status+reason+days  0.1842  0.2138  0.1990  0.9670  0.0558  50.0
t60: app9+teamgames+status+reason+days  0.1479  0.1740  0.1610  0.9778  0.0448  50.0
no report: all lgbm                     0.1980  0.2327  0.2153  0.9624  0.0612  33.0
```
### Target start: test 2025
```
                         ll     auc   brier     acc        n       ntr    base
app9                 0.3356  0.9161  0.1044  0.8552  41388.0  213255.0  0.2929
app9+teamgames       0.2499  0.9500  0.0721  0.9083  41388.0  213255.0  0.2929
no report: all lgbm  0.2391  0.9551  0.0695  0.9109  41388.0  213255.0  0.2929
mid: cum +month      0.2162  0.9626  0.0621  0.9204  41388.0  213255.0  0.2929
mid: all lgbm        0.1976  0.9695  0.0572  0.9251  41388.0  213255.0  0.2929
t90: cum +tank       0.1737  0.9752  0.0492  0.9376  41388.0  213255.0  0.2929
t90: all lgbm        0.1599  0.9790  0.0456  0.9409  41388.0  213255.0  0.2929
t60: cum +month      0.1669  0.9770  0.0470  0.9405  41388.0  213255.0  0.2929
t60: all lgbm        0.1541  0.9805  0.0437  0.9430  41388.0  213255.0  0.2929
```

## Played: non-Out rows, calibration (test 2025), and the 30-feature logistic
```
mid lgbm all: non-Out rows ll 0.336 auc 0.895 n 34093 Out share 0.176 Out played rate 0.0042
                n   pred  actual
q                               
(0.0, 0.1]   8555  0.019   0.013
(0.1, 0.3]   2139  0.203   0.207
(0.3, 0.5]   4156  0.411   0.439
(0.5, 0.7]   3603  0.587   0.620
(0.7, 0.9]   5043  0.824   0.802
(0.9, 1.0]  17892  0.963   0.967
t90 lgbm all: non-Out rows ll 0.2623 auc 0.9254 n 32108 Out share 0.224 Out played rate 0.0003
                n   pred  actual
q                               
(0.0, 0.1]  10025  0.005   0.003
(0.1, 0.3]   1619  0.214   0.222
(0.3, 0.5]   3389  0.405   0.415
(0.5, 0.7]   3166  0.592   0.619
(0.7, 0.9]   3287  0.815   0.804
(0.9, 1.0]  19902  0.978   0.983
t60 lgbm all: non-Out rows ll 0.251 auc 0.928 n 31628 Out share 0.236 Out played rate 0.0002
                n   pred  actual
q                               
(0.0, 0.1]  10344  0.005   0.002
(0.1, 0.3]   1483  0.216   0.210
(0.3, 0.5]   3168  0.406   0.417
(0.5, 0.7]   2893  0.593   0.613
(0.7, 0.9]   3303  0.816   0.806
(0.9, 1.0]  20197  0.979   0.984
REC mid played 30 {'ll': 0.3178, 'auc': 0.9282, 'brier': 0.0996}
REC mid p20 30 {'ll': 0.3298, 'auc': 0.9287, 'brier': 0.1039}
REC mid start 30 {'ll': 0.2188, 'auc': 0.9614, 'brier': 0.0627}
REC t90 played 30 {'ll': 0.2277, 'auc': 0.9631, 'brier': 0.0722}
REC t90 p20 30 {'ll': 0.2808, 'auc': 0.9488, 'brier': 0.0877}
REC t90 start 30 {'ll': 0.1747, 'auc': 0.9746, 'brier': 0.0493}
REC t60 played 30 {'ll': 0.2134, 'auc': 0.9672, 'brier': 0.0673}
REC t60 p20 30 {'ll': 0.2739, 'auc': 0.9514, 'brier': 0.0853}
REC t60 start 30 {'ll': 0.1682, 'auc': 0.9764, 'brier': 0.0474}
```

## Recommendation
1. Fix the population first (recent players + report), and add team-game history. No new data, test log loss 0.434 to 0.385.
2. Add injury status flags, noreport, team Out count and status change: 30 features, plain logistic, fits the current ML service. Skip reason text, age, workload, position, tank, month: complexity with no real gain for logistic.
3. Use the latest report before the app's decision time, and state that time. tip-90 is nearly as good as tip-60. A `mid` only app gets 0.318.
4. LightGBM is clearly better (0.192 vs 0.210 at t60, 0.281 vs 0.314 at mid). This suggests interactions matter. A scikit-learn HistGradientBoostingClassifier in the ML service is the natural next test (not run here).
5. Train and evaluate with the same cutoff that serving uses. Do not train on tip-60 statuses and serve with morning ones.

Scripts: common.py, audit.py, avail.py (builds features.parquet), fit.py, extra.py.
