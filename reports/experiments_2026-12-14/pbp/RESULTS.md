# Play-by-play: what it adds (30-minute scoped study)

Scripts in this folder: `extract.py` (PBP to `pbp.parquet`, regular season 2020-21 to 2025-26), `stints.py` (5-man stints, `stints.parquet`, player events `pev.parquet`, check `minutes_check.parquet`), `analysis.py` (fatigue, patterns, fouls, blowouts, `analysis.json`), `rapm.py` (RAPM and win test, `rapm.json`). Season = start year. 2025 never used for choosing anything; shown only as an untouched check.

## 1. Stints (done)

- Format: 2019-20 mixes old one-row "SUB: X FOR Y" with partial in/out rows (in 32.9k vs out 44.9k rows), so it was skipped. 2020-21 onward has clean paired in/out rows.
- 2021-22 box scores are missing from the cache (only 21 player rows), so starters and team mapping are unavailable: 2021 has no stints. Usable seasons: 2020, 2022, 2023, 2024 (+2025 check).
- Method: period 1 lineup = box-score starters; later periods = players with an event before their first sub in the period, or whose first sub is "out", filled from the previous period's lineup. Stint closes at each lineup change.
- 181.9k stints. Minutes per player vs box score: within 1 min for 99.6-100% of player-games; MAE 0.20 min in 2024 and 2025 (0.49 in 2020-2023, where the box minutes are rounded to whole minutes). 98.7% of games have every player within 1 min.

## 2. Fatigue (done, answer: within-stint fatigue not identifiable; small cumulative effect)

- Value per minute = pts + 1.2 reb + 1.5 ast, events attributed to the on-court player. Expected = player-season rate x exposure (player-season fixed effect). Game-cluster bootstrap, 200 reps.
- By 4-min block since entry (stints split at quarter breaks, so max 3 blocks), 2020-2024: ratio 1.00 / 1.081 / 1.146 (CI 1.077-1.084, 1.139-1.153). Production RISES with stint length. Same in 2025 (1.091, 1.144), starters only and Q1-Q3 only. Implied "fatigue" = -0.076 per block (CI -0.079 to -0.074).
- Reason: selection. Coaches pull players who are cold or ineffective; players who are going well stay on. Player fixed effects remove between-player selection, not this within-game selection. Without an instrument (for example forced exits from fouls) the causal fatigue effect is not identified. The 0.08 guess cannot be confirmed or replaced from this data.
- Cumulative minutes in the game (first 4 min of a stint, same fixed effects): 0-8 min before: 1.00; 8-16: 0.97; 16-24: 0.94; 24-32: 0.93; 32+: 0.88. That is about -3% per 8 minutes, about -1.5% per 4-min block of minutes already played. Still confounded (4th-quarter pace, garbage time).
- Suggested: if a number is needed, use a cumulative-minutes penalty of about 0.015 per block played (range 0 to 0.03), not 0.08 per consecutive block. Label it an assumption.

## 3. RAPM and win prediction (done, answer: no gain over Elo)

- Ridge on stints, separate offence and defence per player, plus home term, target points per 100 possessions (poss = FGA + 0.44 FTA - OREB + TOV), weighted by possessions. Alpha chosen by fitting 2022 and predicting 2023 stints: alpha 3000 (weighted MSE 3652 vs 3673 for the mean; stints are very noisy). Year-to-year correlation of net RAPM 2023 vs 2024: 0.38.
- Variants: prior-season RAPM; multi-year (ridge toward 0.7 x last season); box-score prior (ridge toward per-36 box regression fitted on 2020 and 2022).
- Team rating per game = minutes-weighted prior-season RAPM of players, weights = minutes in the team's earlier games this season (leakage-safe; unknown players -1). Elo: K 20 with margin multiplier, home +100, 0.75 carry-over, not tuned.
- Logistic, train 2023, test 2024 (2025 untouched):

| Features | 2024 log loss | 2024 Brier | 2024 acc | 2025 log loss |
|---|---|---|---|---|
| Elo | 0.6136 | 0.2130 | 0.668 | 0.5980 |
| RAPM prev | 0.6465 | 0.2274 | 0.628 | 0.6558 |
| Elo + RAPM prev | 0.6135 | 0.2130 | 0.666 | 0.5986 |
| Elo + RAPM multi-year | 0.6136 | 0.2131 | 0.668 | 0.5985 |
| Elo + RAPM box prior | 0.6136 | 0.2131 | 0.667 | 0.5988 |

- RAPM adds nothing to Elo for pregame win prediction. Small training set (1 season) is a limit; 2021 is missing.

## 4. Coach substitution patterns (done)

- Stint length (min), median (p10-p90): starters 6.5 (2.3-10.4), bench 4.3 (1.4-7.4). Stints per game: starters 4.8, bench 3.5 (stints split at quarter breaks).
- Starter first exit median 8.0 min; bench first entry median 8.5 min.
- Players entering per team per 4-min block (blocks 1-12): 0.07, 2.47, 2.65, 2.68, 3.37, 1.78, 1.48, 2.43, 2.45, 2.94, 2.66, 2.26. About 28 entries per team per game, so about 2.3 per block. Block 5 (start of Q2) and block 10 peak; block 1 and the start of Q3 (blocks 6-7) are quiet.
- Score margin: starters' share of Q4 minutes by |margin| after Q3: 0-5: 0.62, 5-10: 0.59, 10-15: 0.55, 15-20: 0.46, 20-25: 0.34, 25+: 0.19.
- Fouls: a starter who picks up his 2nd foul in Q1 (before minute 10) is on court 21% of the rest of Q1, vs 53% for other starters on court at the same moment with 0-1 fouls.
- Typical-coach MDP baseline: starters play blocks 1-2, sit block 3 (exit about min 8), return block 4-5, then the mirror in the second half; bench enters around min 8.5 and in early Q2. Use the per-block entry counts above as the target for the baseline.
- Substitution cost: not identifiable as a utility cost from observational data. A practical calibration: choose the cost so the MDP produces about 2.3 entries per team per block (about 28 per game).
- Context persistence: the MDP contexts (balanced, playmaking, rebounding) are not observed. Proxy 1: block label from the team's assist vs rebound z-scores: P(same next block) = 0.344, equal to 0.337 under independence, so no persistence (the 0.6 guess is too high for this kind of context). Proxy 2: score state (lead 6+, close, trail 6+): P(same next block) = 0.75.

## 5. Foul trouble and blowouts by block (done)

- P(starter in foul trouble at block end), threshold 2 in Q1, 3 in Q2, 4 in Q3, 5 in Q4, blocks 1-12: 0.015, 0.060, 0.086, 0.013, 0.035, 0.079, 0.031, 0.066, 0.087, 0.022, 0.045, 0.083.
- P(|margin| >= 20 at block end): 0.000, 0.006, 0.023, 0.045, 0.066, 0.091, 0.122, 0.147, 0.172, 0.190, 0.205, 0.187 (block 12 = final). |margin| >= 15: 0.002 ... 0.336 at block 11, 0.316 final.

## Limits

- 2019 and 2021 seasons not used (format and missing box scores). Free-throw and same-clock sub ordering can attribute an event to the wrong lineup (small: minutes match). Possessions are estimated, not counted.
- Fatigue and context results are observational; selection by the coach dominates.
- Only player-level points, rebounds and assists from events (steals, blocks not used).

## Recommendation for the product spec

1. Worth it: foul-trouble and blowout probabilities by block (simple, stable, directly usable as MDP context transitions: for example a "blowout" context with the per-block chance, and pull starters in Q4 as coaches do).
2. Worth it: the substitution pattern numbers as the "typical coach" baseline and to calibrate the substitution cost (target about 2.3 entries per team per block) and to set the score-state persistence at about 0.75 if contexts become score states.
3. Change the fatigue setting: say in the spec that 0.08 per consecutive block is not supported by data; if kept, use a cumulative penalty near 0.015 per block played and label it as an assumption.
4. Not worth it: RAPM for win prediction (no gain over Elo on 2024 and 2025). It could still be shown as a lineup or player-impact view, but not as a model input.
5. Stint reconstruction itself is solid (99.6%+ of player-games within 1 min) and is the base for all of the above if the team wants it in the backend.
