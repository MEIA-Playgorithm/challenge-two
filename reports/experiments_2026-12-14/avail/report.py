import glob
def txt(f): return ''.join(l for l in open(f) if 'Warning' not in l and 'warnings.warn' not in l)
def block(s): return '```\n'+s.rstrip()+'\n```\n'
m={t:txt(f'model_{t}.txt') for t in ['played','p20','start']}
out=['''# Availability model experiments

## Summary (play = minutes > 0, test season 2025, log loss / AUC)

| Model | mid (D 00:00 ET) | tip-90 | tip-60 |
|---|---|---|---|
| App 9 features (logistic, no report) | 0.434 / 0.871 | same | same |
| App 9 + team-game history (19, logistic) | 0.385 / 0.893 | same | same |
| Recommended 30 features (logistic) | 0.318 / 0.928 | 0.228 / 0.963 | 0.213 / 0.967 |
| All 68 features (logistic, selected on val) | 0.314 / 0.930 | 0.225 / 0.964 | 0.210 / 0.968 |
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
''', block(txt('cov.txt').split('\n',1)[1]),
'''Covers 98.6% of actual appearances. The base rate is 0.63 (the app box population is about 0.8), so log loss is not comparable with the app's 0.338.

## Audit
''', block(txt('audit.txt').split('\n',1)[1]),
'''### Reading of the audit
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
- Logistic C=0.3 and LightGBM parameters were fixed, not tuned. Logistic stopped at 600 iterations, tol 1e-3.

## Feature group effects (validation, mean log loss)
- status is the big gain. Team-game history is second (and dominates for start: dropping it moves 0.158 to 0.241 at t60).
- change helps at t90/t60 (0.256 to 0.249 at t90), nothing at mid.
- reason, days, age, workload, position, month: under 0.001 each once status and history are in. tank: about 0.001.
- Drop-one for status looks small (0.238 to 0.245) only because reason, change and days also encode the status.
''']
for t,s in m.items():
    v,te=s.split('## TEST',1)
    te='## TEST'+te.split('mid cum')[0].split('Traceback')[0]
    out+=[f'\n## Target {t}: validation (llA=2023, llB=2024)\n',block(v.replace('## VALIDATION target '+t,'').strip('\n')),f'### Target {t}: test 2025\n',block(te.split('\n',1)[1])]
out+=['\n## Played: non-Out rows, calibration (test 2025), and the 30-feature logistic\n',block(txt('extra.txt')),
'''
## Recommendation
1. Fix the population first (recent players + report), and add team-game history. No new data, test log loss 0.434 to 0.385.
2. Add injury status flags, noreport, team Out count and status change: 30 features, plain logistic, fits the current ML service. Skip reason text, age, workload, position, tank, month: complexity with no real gain for logistic.
3. Use the latest report before the app's decision time, and state that time. tip-90 is nearly as good as tip-60. A `mid` only app gets 0.318.
4. LightGBM is clearly better (0.192 vs 0.210 at t60, 0.281 vs 0.314 at mid). This suggests interactions matter. A scikit-learn HistGradientBoostingClassifier in the ML service is the natural next test (not run here).
5. Train and evaluate with the same cutoff that serving uses. Do not train on tip-60 statuses and serve with morning ones.

Scripts: common.py, audit.py, avail.py (builds features.parquet), fit.py, extra.py.
''']
s=''.join(out).replace('-','-').replace('-','-')
open('RESULTS.md','w').write(s)
