# Playgorithm spec: the baseline for the rest of the project

**The app no longer follows this draft.** For what it does today, read [Architecture](ARCHITECTURE.md).

Status: draft 3 of 14 December 2026 (experiments of 14 December added, then model cards, screen cards, data contract, game-flow edge cases, build checklist and open questions). The team has not signed it off yet. [Section 9](#9-open-decisions-and-risks) records the choices taken on 14 December; the team can still change them.

Playgorithm is an NBA (National Basketball Association) decision support app for a coach and a general manager. It predicts what will happen, then recommends what to do. This document is the single reference for **what** we build, what each model predicts, what each decision does and what each screen shows. It says what "done" means for each item. It does not say how to write the code. When another guide disagrees with this one, this one wins until the team changes it.

**Contents**

| Part | Sections |
|---|---|
| Start | [0. Read this first](#0-read-this-first) (summary, how to read, conventions) |
| Product | [1. Product](#1-product), [2. Scope](#2-scope-what-is-in-and-what-is-out) |
| Data | [3. System and data](#3-system-and-data) |
| Prediction | [4. Machine learning spec](#4-machine-learning-spec), with the [model cards](#model-cards) |
| Decisions | [5. Decision spec](#5-decision-spec), with the [decision card](#50-decision-card) |
| Contract | [6. API contract](#6-api-contract), with the [data contract per screen](#64-data-contract-per-screen) |
| Screens | [7. Frontend sketch](#7-frontend-sketch), with the [screen cards](#70-screen-cards) and the [game-flow edge cases](#716-edge-cases-across-the-game-flow) |
| Plan | [8. Delivery plan](#8-delivery-plan), with the [build checklist](#85-build-checklist) |
| Decisions | [9. Decisions and risks](#9-open-decisions-and-risks), with the [settled questions](#93-settled-questions) |
| Reference | [10. Appendices](#10-appendices): glossary, document fixes, branches, facts to check, [appendix A](#appendix-a-feature-catalogue-tested-on-14-december) (feature catalogue), [appendix B](#appendix-b-state-of-the-art-and-how-we-use-it) (research) |

## 0. Read this first

### One-page summary

| Question | Answer |
|---|---|
| What is it? | A web app that replays the real 2025-26 NBA season of one team. Before each game it predicts the game and the players, then recommends the starting five, the minutes and the substitution order. At season level it compares "tank" and "compete" and scores a trade. |
| Who uses it? | A head coach (game plan, substitutions) and a general manager (season, trades). Examiners use the Models page to check the evidence. |
| What exists today? | 5 services, 4 pages (Home, Season, Models, Data), 3 trained models (win chance with 45 features, player stats with 17, chance to play with 9), the GA game plan, the MDP substitution grid, the Errors and Wins views. |
| What must we build first (P0)? | The 2021-22 data fix, the GA repair step, the players list of a game taken from before the game, the injury report ingestion, the win model with injury features (Set C), the chance-to-play upgrade, the evidence on the Models page, the AHP priorities, the 3 MDP contexts, the rule-plan comparison, retry and slow-call states. |
| What comes next (P1)? | Minutes model, richer player stat model with ranges, contingency plans, profile trade-off plot, season simulation with a strength shift, tank or compete, trade deadline marker, trade evaluator by plan value, Strategy page, read-only Parameters drawer, document fixes. |
| How do we know it is done? | Each work item in the [build checklist](#85-build-checklist) has a "done when" line. Each model has a target in [section 4.10](#410-targets-and-acceptance). |
| What is not built? | Anything marked P3, salaries, betting, tracking data, login ([non-goals](#non-goals)). |
| Biggest risks? | Test season reuse (2025-26 is "inspected"), injury report timing, 19 days to the feature freeze, with holidays ([section 9.2](#92-project-risks)). |

### Key facts

1. **One sentence.** Playgorithm predicts games and players with linear models, then turns the predictions into 3 kinds of decisions: the season strategy, the game plan and the substitutions.
2. **The focus is the machine learning (ML).** We have 4 prediction models today or soon: win chance, minutes, player stats and chance to play. Each gets baselines, tuning, calibration, a leakage test and honest limits. [Section 4](#4-machine-learning-spec) is the longest section on purpose.
3. **The decisions stay small.** The genetic algorithm (GA) plans the starting five and the minutes. A Markov decision process (MDP) plans the substitution order. The analytic hierarchy process (AHP) sets the value of a player. The season simulation supports the strategy level. [Section 5](#5-decision-spec).
4. **The biggest ML wins use data we already have.** The injury report raises the chance-to-play model from AUC 0.87 to 0.96 ([section 4.6](#46-m4-availability-will-he-play)). The finetune features of the side branch `feature/finetune-prediction` cut the win model log loss on 2024-25 from 0.6155 to 0.5886.
5. **The player stat model can be much better than today.** The app barely beats the last-10 average (points MAE 4.64 against 4.67). Richer history, minutes, opponent and team features reach 4.54, and minutes 4.74 against 5.04 ([appendix A](#appendix-a-feature-catalogue-tested-on-14-december)).
6. **Three faults to fix first.** The app drops the whole 2021-22 season ([section 3](#fix-first-the-app-drops-the-whole-2021-22-season-p0-bug)). The app GA lands about 4 to 6% below the best plan (measured), and a repair step fixes it ([section 5.2](#52-game-plan-with-the-ga-dec-2-p0)). The players list of a game comes from that game's own box score ([section 7.16](#716-edge-cases-across-the-game-flow)).
7. **The biggest hidden risk.** We looked at the 2025-26 test season in many experiments, so its test scores are optimistic. The clean holdout is the 160 games of 2026-27 that the finetune branch scored once with a frozen specification. More 2026-27 games count only when new data arrives ([section 4.1](#41-rules-for-every-model)).

### How to read this document

| You are | Read |
|---|---|
| A teammate who needs your task | The [build checklist](#85-build-checklist), then the card of your item (model, decision or screen) |
| Working on ML | [Section 4](#4-machine-learning-spec), then [section 3](#3-system-and-data) |
| Working on decisions | [Section 5](#5-decision-spec) |
| Working on the web app | [Section 7](#7-frontend-sketch), then the API table in [section 6](#6-api-contract) |
| An examiner or reviewer | Sections 1, 4.9, 4.10, 5.7 and 9 |
| New to basketball or ML words | [The glossary](#101-glossary) |

### Conventions

| Mark | Meaning |
|---|---|
| **Exists** | Built and running on `origin/development` today |
| **Change** | Exists, and this spec changes its behaviour |
| **New** | Not built yet |
| **P0 to P3** | Priority tier ([section 2](#2-scope-what-is-in-and-what-is-out)) |
| **Measured** | A number from the repository, the app or the local experiments of 14 December |
| **Proposed** | A threshold or default this spec suggests. Nobody has tested it. |
| **Inspected** | A score on the 2025-26 test season, which we looked at many times. It is optimistic. |
| IDs | `ML-n` and `DEC-n` and `FE-n` are features ([feature table](#feature-table)). `M1` to `M5` and `S1` are models. `B-nn` are build checklist items ([section 8.5](#85-build-checklist)). |

Every feature and screen uses the same short card: purpose and user, status, priority, depends on, inputs, outputs, what the user can do and customise, states, edge cases and acceptance criteria. Model cards add the target, the features with their source, the baseline and the success threshold.

### Where this spec comes from

| Source | What we took |
|---|---|
| `feature/ml-reports-api` (merged into `development`) | The built app: 5 services, 3 models, the GA, the MDP, the Season page |
| `origin/feature/finetune-prediction` | 9 rounds of win-model experiments (rounds 2 to 10) and a forward test on 2026-27 |
| `origin/development` | The app, plus the LaTeX report with its state of the art and 11 cited papers |
| `docs/` (21 guides, 8 of them with uncommitted changes) | Course alignment, the 7 December meeting prep, the feature list, the data guides |
| Web research of 12 and 14 December 2026 | Benchmarks and papers ([appendix B](#appendix-b-state-of-the-art-and-how-we-use-it)) |
| Experiments of 14 December on the repository data | Feature tests for all models, play-by-play tests, the GA against the exact optimum. Run locally; the code is not in the repository. |

## 1. Product

### Who uses it and what for

| User | Question | Level | Answered by |
|---|---|---|---|
| General manager | Do we tank or compete? Is this trade worth it? | Season (strategic: months to years) | Season simulation, trade evaluator |
| Head coach | Who starts and how many minutes does each player get? | Game plan (operational: before the game) | Prediction models, AHP, GA |
| Head coach | When does each player enter and leave? | Substitutions (operational: during the game) | MDP |
| Everyone | Can I trust the numbers? | Evidence | Models page |

Every feature must serve 1 of these 3 levels or the evidence page. A feature that does not is out of scope.

### The replay idea

The app replays the real 2025-26 season of the team you choose. A **replay point** says how many games are played. Games before it show their real result. The next game is the one you plan. This lets us score every prediction and decision against what really happened, with no leakage. The app can also follow the live 2026-27 season when new data arrives.

### Non-goals

We do not build:

- Real-time tracking, shot charts or play-by-play models. We have box scores and injury reports only.
- Betting advice. We compare against the closing line in the paper at most. We have no odds data.
- Salary, contract or salary cap logic. We have no salary data. Trades skip the salary match and say so on the page.
- Draft prospect scouting. It is parked.
- A mobile app. The web app works on a laptop screen first.
- Login, accounts or multi-user data. The app has no authentication, so it is a local demo tool.

## 2. Scope: what is in and what is out

Four tiers. P0 and P1 are the promise. P2 is built only when a package finishes early. P3 is written down so nobody builds it by accident.

| Tier | Meaning | Rule |
|---|---|---|
| **P0 Must** | The demo breaks without it | Done by the go or no-go check on 24 December |
| **P1 Should** | Makes the 3 levels complete | Done by the feature freeze on 2 January |
| **P2 Could** | Improves a P0 or P1 | Only after the owner finishes P0 and P1 |
| **P3 Parked** | Costs methods or pages we do not have | Do not build |

### Feature table

IDs with a dash are new to this spec. Feature IDs name work, model IDs name models:

| Feature | Model | Feature | Model |
|---|---|---|---|
| ML-1, ML-1b, ML-6 (explains) | M1 | ML-5, ML-5a, ML-9 | M3 |
| ML-3, ML-10 | M4 | ML-7 | M5 |
| ML-4 | M2 | ML-8 | S1 |

Old IDs from [features](FEATURES.md) are in brackets. Watch out: ML-5a (ranges) is ML6 there, and ML-6 (drivers) is ML5 there.

| ID | Feature | Level | Tier | Status | Section |
|---|---|---|---|---|---|
| ML-1 | Win chance model with injury-report features (port from the finetune branch) | All | P0 | Change | 4.3 |
| ML-2 | Evidence package: baselines, time-ordered tuning (a backend script that writes a JSON per model), calibration diagram, leakage tests, ablations | Evidence | P0 | Change | 4.9 |
| ML-3 | Chance to play: more players, team-game history, injury status, report 90 minutes before tip | Game | P0 | Change | 4.6 |
| ML-4 | Minutes model | Game | P1 | New | 4.4 |
| ML-1b | Roster strength columns added to the win model features | Season, game | P2 | New | 4.3 |
| ML-5 | Richer player stat model (history, minutes, opponent, team context), 4 more stats | Game | P1 | Change | 4.5 |
| ML-5a | Stat ranges from residual quantiles of today's totals model (ML6) | Game | P1 | Change | 4.5 |
| ML-6 | Win chance drivers (ML5) | Game | P2 | New | 4.3 |
| ML-7 | Roster-aware win chance (lineup-aware team rating) | Season, game | P2 | New | 4.7 |
| ML-8 | Season simulation of our team with a team-strength shift. The 30-team league version is P2. | Season | P1 | Change | 4.8 |
| ML-9 | Steals and blocks as AHP criteria (defence). ML-5 already predicts them. | Game | P2 | New | 4.5 |
| ML-10 | Chance to play 20 or more minutes, chance to start | Game | P2 | New | 4.6 |
| DEC-1 | AHP coach priorities with 4 ready profiles, a custom one and a consistency check (PD2 cut down) | Game | P0 | New | 5.1 |
| DEC-2 | GA game plan with locks, diminishing returns (PD10) and 10-seed stability | Game | P0 | Change | 5.2 |
| DEC-3 | MDP substitution order with all 3 contexts | Game | P0 | Change | 5.3 |
| DEC-4 | Live replan after an injury or foul trouble (PD7) | Game | P2 | New | 5.4 |
| DEC-5 | GA plan against rule plans and a realised-value backtest (EV1) | Evidence | P0 | New | 5.7 |
| DEC-6 | Profile trade-off plot with dominance (PD8 cut down) | Game | P1 | New | 5.1 |
| DEC-7 | Tank or compete (OC1 cut down) | Season | P1 | New | 5.5 |
| DEC-8 | Trade evaluator by plan value (OC2). The wins version needs M5 and is P3. | Season | P1 | New | 5.6 |
| DEC-9 | Trade deadline on the calendar (OC9) | Season | P1 | New | 5.6 |
| DEC-10 | Contingency plans: for each Doubtful or Questionable player, a second plan without that player | Game | P1 | New | 5.2 |
| DEC-11 | Robust plan option: prefer players whose production is stable | Game | P2 | New | 5.2 |
| DEC-12 | Decision regret: score a plan against the best plan in hindsight | Evidence | P2 | New | 5.7 |
| DEC-13 | GA repair step, tested against the exact optimum | Game | P0 | New | 5.2 |
| DEC-14 | Score-state contexts in the MDP (lead, close, trail) | Game | P2 | New | 5.3 |
| DEC-15 | Foul trouble and blowout scenarios from play-by-play rates | Game | P2 | New | 5.3 |
| DEC-16 | Typical coach baseline from real substitution patterns | Evidence | P2 | New | 5.3 |
| FE-1 | Models page with baselines, charts and honest notes | Evidence | P0 | Change | 7.8 |
| FE-2 | Strategy page (tank or compete, trades) | Season | P1 | New | 7.7 |
| FE-3 | Parameters drawer: read-only list of every hand-set number, plus 3 sliders (diminishing returns, fatigue, substitution cost) on the Decide strip. Editing all values is P2. | All | P1 | New | 7.10 |
| FE-4 | Retry buttons, expected time on slow calls and stored results made by a warm-up script. A job queue with progress and Cancel is P2. | All | P0 | Change | 7.11 |
| P3 | Matchup game (PD1), trade partner search (OC3), exact check (EV3 and PD4), rest planner (PD6), search method comparison (PD3), model zoo (ML2 old, ML8, ML9 old, ML10), trade likelihood (OC4), aging curve (OC6), contract decision (OC7), draft value (OC8), staff vote (PD9) | none | P3 | Not built | none |

### Methods rule

The 7 December meeting prep proposes 3 methods plus 1 weight step:

| Method | Used for |
|---|---|
| Linear models (linear, ridge and logistic regression) | All predictions |
| Genetic algorithm | Starting five and minutes |
| Markov decision process | Substitution order |
| AHP (a weight step, not a solver) | Player value and the MDP context bonus |

This spec follows that rule. Two things stay inside it:

- **Comparison rows are not methods.** The Models page may show gradient boosting or Elo as a comparison row, using results we already have (round 7 of the finetune branch). We do not deploy them.
- **Season simulation is a tool, not a method.** It is Monte Carlo with the win chances. It decides nothing alone.

`AGENTS.md` still says "2 algorithms". The team must change it to match the rule above ([section 9, decision 1](#9-open-decisions-and-risks)).

## 3. System and data

### Architecture

Five services, wired by hand. Nothing in this section changes, except the new endpoints in [section 6](#6-api-contract).

```mermaid
flowchart LR
  FE["Frontend<br/>React, Vite, Mantine<br/>port 4173"] -->|HTTP| BE["Backend<br/>FastAPI, all basketball rules<br/>port 8000"]
  BE -->|features in, predictions out| ML["ML service<br/>scikit-learn, no basketball<br/>port 8001"]
  BE -->|items and limits in, choices out| DE["Decisions service<br/>generic GA, no basketball<br/>port 8002"]
  BE --> DB[("PostgreSQL<br/>port 5432")]
  ML --> DB
  ML --> MODELS[["models/ folder<br/>model.joblib, metrics.json"]]
```

| Service | Owns | Does not own |
|---|---|---|
| Frontend | Screens, local replay state, charts | Any model or rule |
| Backend | Data preparation, features, the 3 prediction flows, the plan builder, the MDP, the season simulation, AHP | scikit-learn, the GA loop |
| ML service | Train, tune, evaluate, store and serve linear models | Any basketball name |
| Decisions service | The GA loop | Any basketball name |
| Database | Prepared tables and feature tables | Models |

### Data we use

| Source | Use | Status |
|---|---|---|
| `kaggle_eoinamoore_historical_nba` | Games, team box scores, player box scores, players | In use. The main source. |
| `sportsdataverse_injuries` | Official injury reports, December 2018 to November 2026, 1,347,766 rows | **Not in the app yet.** P0 for ML-1 and ML-3. |
| `kaggle_eoinamoore_historical_nba/LeagueSchedule*` | Fixtures of future games, the 2026-27 schedule | Used in the finetune forward test. Needed for ML-8. |
| `boxscorelab` | Standings cross-check | Optional |
| `kaggle_wyattowalsh`, `nathanlauga` | Cross-checks | Not used |

Prepared scope: regular season games from 2019-20 to 2025-26 (8,283 games, 16,566 team-game rows, 215,473 player-game rows). The 2026-27 games up to 10 November 2026 are the forward holdout (160 regular season games).

### Splits

| Role | Seasons | Games (win model) | Use |
|---|---|---|---|
| Train | 2019-20 to 2023-24 | 5,829 | Fit |
| Validation | 2024-25 | 1,224 (scripts, finetune) or 1,226 (app) | Choose settings |
| Test | 2025-26 | 1,230 | Report. **Already inspected 9 times.** |
| Forward holdout | 2026-27, 20 October to 10 November 2026 | 160 | The only clean test, and already used once. The ported model must reproduce the frozen specification. New games count only after a data refresh. |

The finetune branch used 2 folds for tuning: train before 2023 and validate on 2023-24, then train before 2024 and validate on 2024-25. It selects by the mean log loss of the 2 folds. We keep this rule ([section 4.1](#41-rules-for-every-model)).

### Leakage rules

These rules hold for every table and feature. A test must prove each one.

1. A feature for a game uses only games on earlier calendar days. Games on the same day all see the same history.
2. Injury snapshots count only when published before the model's cutoff time. The win model (Set C) keeps the strict rule of the finetune branch: before 00:00 US Eastern of game day. The availability model uses 90 minutes before tip (section 4.6). The app shows the cutoff beside each prediction.
3. Imputers and scalers fit on the training rows only. In tuning folds they refit inside each fold.
4. The split is by season. No random split. Random splits only appear in the leakage test, to show how much they would inflate the score.
5. A player needs at least 5 earlier games in the season for a model prediction. With fewer, the app shows the last-10 average and labels it "average".
6. The backend never uses the result, score or box score of the game being predicted, except in the Review screen after the game. This includes **who is listed** for the game: today the players list breaks this rule (item B-03, [section 7.16](#716-edge-cases-across-the-game-flow)).
7. Previous-season values (priors) come from complete earlier seasons only.

### Fix first: the app drops the whole 2021-22 season (P0 bug)

`backend/src/preparation/clean_data.py` (line 69) removes every player row with a blank team id. In `PlayerStatistics.csv`, 31,297 of the 31,321 rows of 2021-22 have a blank `playerteamId`. So the app has no 2021-22 player rows: the player and availability models train on 4 seasons, not 5. This also explains why the app trains on 86,235 player rows and the earlier scripts on 109,235. The team-game table is not affected.

| Item | Rule |
|---|---|
| Fix | When `playerteamId` is blank, take the team from the game: `home` = 1 gives the home team id of `Games.csv`, else the away team id. Every blank row of 2021-22 can be recovered this way. The same rule covers about 150 blank rows in each of 2024-25 and 2025-26. |
| Test | After preparation, every season from 2019-20 has about 26,000 to 33,000 player rows. Add this as a test. |
| After the fix | Run preparation and training again. The app numbers (today's models) were measured without 2021-22 and will move. The 14 December experiments include it, with the team taken from the home flag. |

2021-22 also has no starting position and no bench points. Features that use them need a missing value rule.

### Known data limits (say them in the paper)

| Limit | Effect |
|---|---|
| Minutes were whole numbers from 2015-16 to 2022-23, and team minutes sum to about 235, not 240 | Minute targets are slightly noisy in older seasons |
| Starting position is known only after the game | The starting five of a past game is a label, not a feature |
| 23% of players have no usable position flag | The position rule falls back to the most common starting position, then to forward |
| Injury report times and time zones are not fully verified | The win model uses the midnight rule. Availability uses the report 90 minutes before tip. We report the audit counts. |
| Games of 2024-25 are missing in the source | The scripts count 1,224 games and the app 1,226, not 1,230. Say which one you use. |
| No salary, contract or trade detail data | The Strategy page labels trade results as estimates |

## 4. Machine learning spec

This is the focus of the project. Parts 4.1 and 4.2 set the rules, the list and the [model cards](#model-cards). Parts 4.3 to 4.8 hold the experiments and reasons for each model. Part 4.9 describes the evidence we show. Parts 4.10 to 4.12 give the targets, the risks and a recorded negative result. The feature catalogue and the research sources are in [appendix A](#appendix-a-feature-catalogue-tested-on-14-december) and [appendix B](#appendix-b-state-of-the-art-and-how-we-use-it).

### 4.1 Rules for every model

**The rules in 10 lines**

1. **Walk forward in time.** Train on earlier seasons, tune on later ones, test on the latest.
2. **Select by log loss or MAE, never by accuracy.** Calibration beats accuracy for decisions (Walsh and Joshi, 2024).
3. **Use 2 tuning folds.** Fold A: train before 2023, validate on 2023-24. Fold B: train before 2024, validate on 2024-25. Select by the mean of the 2 scores.
4. **Compare every model with at least 2 baselines in the same table.** A model with no baseline is not reported.
5. **Tune once, on validation, with a written grid.** Then freeze.
6. **Refit on train plus validation before the final test.** Today the app fits on 2019-20 to 2023-24 only. The finetune branch refits on seasons up to 2024. The spec follows the finetune branch.
7. **Treat 2025-26 as spent.** We used it for 9 rounds. Report its numbers with the label "inspected". The clean test is the forward holdout.
8. **The forward holdout rule.** The finetune branch froze its specification (Set C, C = 0.1, half-life 730, median imputer with missing flags, threshold 0.5) and scored 160 games of 2026-27 once. The ported model must reproduce that specification exactly. If it differs in any choice, the 160 games are spent for it too, and the panel says so. A rolling panel needs a data refresh step that no package owns, so it is P2.
9. **Show uncertainty.** Give a paired block bootstrap interval (resample whole game days) for every claim that one model beats another. With 160 games, most intervals include zero. Say so.
10. **Keep the models linear.** Gradient boosting, random forests and Elo appear only as comparison rows.

**The scores we report**

| Task | Main score | Also report |
|---|---|---|
| Win chance, chance to play | Log loss | Brier score, ROC AUC, accuracy at 0.5, expected calibration error (ECE), reliability diagram |
| Player stats, minutes | MAE (mean absolute error) | RMSE, R squared, MAE against baseline, residual plot |
| Season wins | Coverage of the 90% interval across past seasons | Mean error of expected wins, CRPS (continuous ranked probability score) |

**Why log loss.** A model that says 70% and wins 70% of the time is useful to a planner. A model that is right more often but overconfident is not. Log loss rewards honest probabilities.

### 4.2 The model list

| ID | Model | Predicts | Technique | Tier | Status |
|---|---|---|---|---|---|
| M1 | `game_result` | Chance the home team wins | Logistic regression | P0 | Built (45 features). Upgrade to the finetune feature set. |
| M2 | `player_minutes` | Minutes of a player who plays | Ridge regression | P1 | New. Measured 5.9% better than the last-10 average ([appendix A](#appendix-a-feature-catalogue-tested-on-14-december)). |
| M3 | `player_performance` (richer) | Points, rebounds, assists, steals, blocks, turnovers, threes per game | Ridge regression | P1 | Built with 17 features. Add the features of [appendix A](#appendix-a-feature-catalogue-tested-on-14-december). |
| M4 | `availability` | Chance the player plays | Logistic regression | P0 | Built (9 features). Fix the population, add history and injury status (section 4.6). |
| M5 | `game_result_roster` | Win chance that sees who plays | Logistic regression | P2 | New. Adds a roster strength feature to M1. |
| S1 | Season simulation | Distribution of final wins, playoff and lottery chances | Monte Carlo over M1 | P1 | Exists for one team. P1 adds the strength shift. All 30 teams is P2. |

How the models feed each other:

```mermaid
flowchart TB
  D[("Prepared tables<br/>games, team_games, player_games<br/>injury reports")] --> F["Feature builders<br/>earlier days only"]
  F --> M1["M1 game_result<br/>win chance"]
  F --> M4["M4 availability<br/>chance to play"]
  F --> M2["M2 player_minutes<br/>expected minutes"]
  F --> M3["M3 player_performance<br/>stats per game"]
  M4 --> V["Player value<br/>(M3 total / M2 minutes) x chance to play"]
  M3 --> V
  M2 --> V
  AHP["AHP weights<br/>coach priorities"] --> V
  V --> GA["GA game plan"]
  V --> MDP["MDP substitutions"]
  M4 --> M5["M5 roster-aware win chance (P2)"]
  M2 --> M5
  M3 --> M5
  M1 --> S1["Season simulation"]
  M5 -.-> S1
  S1 --> SEASON["Tank or compete, trades"]
  M5 -.-> SEASON
```

#### Model cards

One card per model. The card is the contract: what the model must answer, from which data, and how we judge it. The sections after the cards (4.3 to 4.8) hold the experiments and the reasons. Targets with a number are in [section 4.10](#410-targets-and-acceptance) and are not repeated here.

Source file names are short: `Games`, `TeamStatistics`, `PlayerStatistics`, `Players` and `LeagueSchedule<yy_yy>` (fixtures) are in `data/csv/kaggle_eoinamoore_historical_nba/`. `injury_report_<year>` is in `data/csv/sportsdataverse_injuries/`.

**Common rules for every card**

| Rule | Value |
|---|---|
| Split | Train 2019-20 to 2023-24, validation 2024-25, test 2025-26 (inspected), forward holdout 2026-27 ([splits](#splits)). Tuning uses folds A and B ([section 4.1](#41-rules-for-every-model)). |
| Known when | Box score features: end of the previous calendar day. Injury features: the cutoff of the model (00:00 US Eastern of game day for M1, M2 and M3, as tested; 90 minutes before tip for M4). The 90-minute report is untested for M2 and M3, so it is P2 for them. |
| Leakage | The [leakage rules](#leakage-rules) apply to every feature. A feature that breaks one is removed, not patched. |
| Regular season only | Rows come from games with `gameType` = Regular Season. Play-in and playoff games are not rows and not history. |
| Overtime | A game with overtime is a normal row. Its box score counts in history as it is. The win target counts the final result. Minutes targets keep the real minutes, so team minutes exceed 240 in those games (see [question Q4](#93-settled-questions)). |

##### M1 `game_result`: win chance (Change, P0)

| Field | Value |
|---|---|
| Question | What is the chance the home team wins this game, with what we knew before game day? |
| Prediction unit | 1 regular season game, seen from the home team (`game_id`) |
| Target | `home_win` = 1 when `homeScore` is above `awayScore` in `Games`, else 0 |
| Output | `win_probability` (home team, 0 to 1) and `technique`. The backend gives the chosen team p at home and 1 - p away. |
| Baselines | (1) Constant: the home win rate of the training rows. (2) Elo difference alone in a logistic model. |
| Success | Beats both baselines on validation log loss, fold B and mean of the 2 folds ([targets](#410-targets-and-acceptance)) |
| Fallback | No earlier game this season: window features are missing, the median imputer fills them and a missing flag says so (Set C). No injury report for a team: report flag 0, counts 0. Model file missing: the win chance card says "Not trained" and the season views that need it show the [missing model state](#711-states-and-slow-calls-fe-4). |
| Shown | Predict step win chance card, Review "Win chance before", Errors view, Wins view |
| Feeds | S1 season simulation, then tank or compete and the trade evaluator (wins version). It does not feed the GA or the MDP. |

Features today (Set A, 45 columns, Exists). Each is home minus away, over 3 windows (last 5 games, last 10 games, season to date):

| Feature | Plain definition | Source (file: column) |
|---|---|---|
| `win` | Share of games won | `TeamStatistics`: `win` |
| `points_for`, `points_against`, `margin` | Points scored, allowed, and their difference per game | `TeamStatistics`: `teamScore`, opponent row `teamScore` |
| `assists`, `rebounds`, `turnovers` | Per game | `TeamStatistics`: `assists`, `reboundsTotal`, `turnovers` |
| `fg_percentage`, `three_percentage`, `ft_percentage` | Made over attempted | `TeamStatistics`: field goal, three-pointer and free throw made and attempted |
| `effective_fg_percentage` | Field goal rate with a three worth 1.5 field goals | Same columns |
| `offensive_rating`, `defensive_rating` | Points scored and allowed per 100 possessions. Possessions are estimated from attempts, free throws, offensive rebounds and turnovers of both teams. | `TeamStatistics` |
| `home_games_played`, `away_games_played` | Games played this season before this game | `Games` |
| `home_rest_days`, `away_rest_days`, `home_back_to_back`, `away_back_to_back` | Days since the last game, and 1 when it was yesterday | `Games`: `gameDateTimeEst` |

`backend/config.yaml` also lists 3 strength columns (`diff_previous_win`, `diff_previous_margin`, `diff_opponent_adjusted_margin`). The stored model has 45 features, so it was trained before they were added. The next retrain gives 48 unless the config changes. The team must say which set is "Set A" in the paper ([Q1](#93-settled-questions)).

Target features (Set C, 38 columns, New): the 5 groups in [section 4.3](#43-m1-game_result-the-win-chance). The injury groups read `injury_report_<year>`: `current_status`, `report_datetime`, `team_id`, `person_id`, `game_id`. Only rows with `report_datetime` before 00:00 US Eastern of game day count. Burden changes read the usual points, rebounds and assists of the listed players from `PlayerStatistics` on earlier days.

##### M2 `player_minutes`: expected minutes (New, P1)

| Field | Value |
|---|---|
| Question | If this player plays, how many minutes does he play? |
| Prediction unit | 1 player in 1 game, for players with minutes above 0 and at least 5 earlier games this season |
| Target | `minutes` (from `PlayerStatistics`: `numMinutes`, as a decimal number) |
| Output | `minutes_prediction {value, low, high}`. Low and high add the 10th and 90th percentiles of the residuals of the previous season, in 10 equal-size bins (deciles) of the predicted value. The same rule gives the M3 ranges. |
| Baselines | (1) Mean minutes of the last 10 played games (today's plan input). (2) Season mean minutes. |
| Success | At least 5% lower MAE than the last-10 mean, in the app (proposed; the experiment measured 5.9%) |
| Fallback | Fewer than 5 earlier games: last-10 mean with the "average" badge. No earlier game: no prediction, "No earlier game", left out of Decide. Model missing: last-10 mean for everyone and the Models page says "Not trained". |
| Shown | Predict Min column with its range, Decide Players card, Review "Min plan / actual" |
| Feeds | The denominator of value per minute, the GA cap (when ranges are on), the MDP budgets, M5 |

| Feature group | Plain definition | Source (file: column) | Leakage note |
|---|---|---|---|
| Recent load | Mean minutes over the last 3, 5 and 10 played games, season mean | `PlayerStatistics`: `numMinutes` | Earlier days only |
| Role | Share of starts in the last 10 played games, mean minutes as starter and as reserve | `PlayerStatistics`: `startingPosition` (blank = reserve) | The start of this game is a label, never a feature |
| Schedule | Rest days (capped at 30), back-to-back, games in the last 7 days, home | `Games`: `gameDateTimeEst`, `PlayerStatistics`: `home` | Schedule is known in advance |
| Team context | Usual minutes of teammates listed Out, number of Out teammates | `injury_report_<year>`: `current_status`; minutes from `PlayerStatistics` | Report before 00:00 US Eastern of game day only |
| Player | Games played this season, days since return from a missed game, fouls per game | `PlayerStatistics`: `foulsPersonal` | Earlier days only |

##### M3 `player_performance`: stats per game (Change, P1)

| Field | Value |
|---|---|
| Question | If this player plays, how many points, rebounds and assists does he record? P1 adds steals, blocks, turnovers and threes. |
| Prediction unit | 1 player in 1 game, minutes above 0 and at least 5 earlier games this season |
| Target | Today: `points`, `rebounds_total`, `assists`. New: `steals`, `blocks`, `turnovers`, `three_pointers_made`. All from `PlayerStatistics`. |
| Output | One value per stat and `source` ("model" or "average"). Today `spread` is the validation MAE of each stat, the same for every player. New: an 80% range per player and stat. |
| Baselines | (1) Last-10 average of the stat (the fallback). (2) The app model of 17 features, for the richer version. |
| Success | Points MAE at least 2% below the last-10 average in the app (proposed). Range coverage 76% to 84%. |
| Fallback | Same as M2. The Predict table shows "average" when the last-10 average replaces the model. |
| Shown | Predict Pts, Reb, Ast columns with ranges, Decide value per minute, Review errors, Errors view MAE |
| Feeds | Value per minute (with M2 and the AHP weights), then the GA and the MDP, and M5 |

Features today (17 columns, Exists): `home`, `history_count` (earlier games this season), `rest_days`, and the mean of the last 5 and last 10 games of `points`, `rebounds_total`, `assists`, `steals`, `blocks`, `turnovers` and `field_goals_attempted`. Source: `PlayerStatistics`. New features: groups p1, p3, p4 and p5 of [appendix A](#appendix-a-feature-catalogue-tested-on-14-december). Groups p2 and p6 are rejected.

##### M4 `availability`: chance to play (Change, P0)

| Field | Value |
|---|---|
| Question | What is the chance this player appears in this game (minutes above 0)? |
| Prediction unit | 1 player in 1 game. New population: every player whose last game for this team is within 30 days, plus every player on the team's last injury report published before 00:00 US Eastern of game day. The midnight report fixes the list, so the list is the same for both cutoffs. The first team game of a season follows [Q12](#93-settled-questions). For a team's first game of the season: players with a game for this team in the previous season, plus the midnight injury report ([Q12](#93-settled-questions)). |
| Training rows | Seasons 2019-20 to 2023-24, as the common split. The experiments also used the partial 2018-19 season and dropped first team games and games with no report 60 minutes before tip, so app numbers may differ slightly from section 4.6. |
| Target | `played` = 1 when `numMinutes` in `PlayerStatistics` is above 0. A player with no box score row for the game counts as 0. |
| Output | `availability` (0 to 1). New: `status` (the last report status before the cutoff, or none), `cutoff` (the report time used). |
| Baselines | (1) Constant base rate of the training rows. (2) "Always plays". (3) Today's 9-feature model on the new population. |
| Success | Log loss targets in [section 4.10](#410-targets-and-acceptance) |
| Fallback | No report for the team: "no report" flag on, status features 0. No earlier game: the player is listed with "No earlier game" and left out of Decide. Model missing: every player gets 1.0, no Doubtful badge, and the page says the model is missing. |
| Shown | Predict Plays column and Doubtful badge, Decide Players card, Roster tab (P1), Review availability tile |
| Feeds | Value times chance to play in the GA and the MDP, the start rule (under the threshold cannot start), contingency plans (DEC-10), M5 |

| Feature (today, 9) | Plain definition | Source |
|---|---|---|
| `played_share_last5`, `played_share_last10` | Share of his last 5 and 10 listed games with minutes above 0 | `PlayerStatistics` |
| `played_previous` | 1 when he played his last listed game | `PlayerStatistics` |
| `missed_streak` | Listed games missed in a row | `PlayerStatistics` |
| `days_since_last_played` | Days since his last game with minutes | `PlayerStatistics`, `Games` |
| `minutes_last10` | Mean minutes over his last 10 played games | `PlayerStatistics`: `numMinutes` |
| `season_listed_games` | Listed games this season | `PlayerStatistics` |
| `team_back_to_back`, `home` | Team played yesterday; home game | `Games` |

New features (21 more, to 30): share played, minutes, share with 20 or more minutes, starts and missed streak over the **team's** last games (not his listed games); status flags Out, Doubtful, Questionable, Probable; "no report"; change of status (`previous_status` to `current_status`); number of Out teammates. Source: `injury_report_<year>` with `report_datetime` before tip minus 90 minutes, tip from `Games`: `gameDateTimeEst`. Report times carry no time zone; we read them as US Eastern ([section 4.6](#46-m4-availability-will-he-play)).

##### M5 `game_result_roster` (New, P2) and S1 season simulation (Change, P1)

| Field | M5 | S1 |
|---|---|---|
| Question | Win chance that reacts to who plays | Distribution of final wins and of playoff, play-in and lottery places |
| Unit | 1 game | 1 team-season from a replay date |
| Target | `home_win` | None (a simulation). Judged on real final wins. |
| Inputs | Set C plus roster strength from M2, M3, M4 ([section 4.7](#47-m5-game_result_roster-a-win-chance-that-sees-who-plays-p2)) | M1 chances of every remaining game, `LeagueSchedule` fixtures, a team-strength shift |
| Output | `win_probability` | Expected wins, 90% range, histogram, place chances |
| Baseline | Set C | Independent games with fixed chances (today) |
| Success | 0.002 lower log loss on both folds | 90% coverage 80% to 98% on 2024-25 (proposed) |
| Fallback | Drop M5, use plan value | None needed: if M1 is missing the Wins view shows the missing model state |
| Shown | Strategy trades (wins version) | Wins view, Strategy page |

### 4.3 M1 `game_result`: the win chance

The contract (question, target, output, baselines, fallback) is in the [M1 card](#m1-game_result-win-chance-change-p0). In the app today the split has 5,829 train, 1,226 validation and 1,230 test games.

#### Feature sets, from today's to the target

| Set | Features | Technique and settings | Validation log loss, fold B (2024-25) | Test (2025-26, inspected) |
|---|---|---|---|---|
| **Set A: the app today** | 45: 3 windows (last 5, last 10, season) times 13 measures, as home minus away, plus games played, rest days and back-to-back for each team | Logistic, C = 1, mean imputer, scaler | 0.6155 | Accuracy 0.666, log loss 0.614, AUC 0.720 |
| **Set B: report model** | Set A plus `elo_difference` (46) | Logistic, C = 0.1, median imputer with missing flags | 0.6032 | Accuracy 0.672, log loss 0.603, AUC 0.729 |
| **Set C: finetune "compact"** (target) | 38: score history (14) and margin ratings (6), Out players (4), report flags (4), burden changes (10) | Logistic, C = 0.1, recency weight half-life 730 days, scaler, median imputer with missing flags (needs a new `imputer` option in the ML service) | 0.5886 (mean of the 2 folds: 0.5947) | Accuracy 0.693, log loss 0.585, AUC 0.750 |
| Round 9: Set C plus out-player impact (4) | 42 | Same | Mean of 2 folds 0.5942 | Log loss 0.585 |
| Round 10: Set C plus travel distance (5) | 43 | Same | Mean of 2 folds 0.5938 | Log loss 0.586 |

Read the table with care:

- The test column is optimistic. We used the test season to choose between versions 9 times.
- The forward holdout (160 games of 2026-27) is the honest check. The frozen Set C model scored accuracy 0.694 and log loss 0.581, against 0.592 for the old score-history model and 0.593 for Elo. All gaps are in the right direction, but the paired interval includes zero.
- Rounds 9 and 10 gain 0.0005 to 0.0008 log loss. That is smaller than the noise. Do not port them. Port Set C.

**Tested on 14 December: player-based roster strength.** We built a second feature set from the box scores and the injury report (27 columns, train from 2010, half-life 4 seasons). Mean log loss of the 2 folds 0.5915 to 0.5928, against 0.5947 for Set C. Test 2025-26: 0.584 against 0.585. The 2 pipelines differ (training window, Elo, feature code), so the numbers are not directly comparable. Set C stays the target until ML-1b tests the roster columns inside one pipeline. The experiment does show where the signal is:

| Feature group, added alone to Elo, margin and rest | Change in log loss (95% interval) |
|---|---|
| Roster strength: average game score and plus-minus of the available players, filled to 240 minutes | -0.0105 (-0.0162 to -0.0050) |
| Injury counts and missing production | -0.0063 (-0.0097 to -0.0027), and almost nothing after roster strength |
| Luck and win percentage | -0.0045 |
| Efficiency ratings and four factors | -0.0036 |
| New season priors | -0.0025 |
| Travel, time zone, altitude, game density | 0.0000 |

**Next step (ML-1b, P2).** Add 4 roster strength columns (`av_gs`, `av_pm`, `full_gs`, `full_pm`) to Set C. Keep them only if both folds improve. This also gives M5 (section 4.7) almost for free, because the same columns change when the coach locks a player out. LightGBM was worse than logistic regression here (0.602 against 0.593), which supports the linear choice.

**What Set C contains.** Checked on 14 December against the "compact" group of `scripts/finetune_availability_deltas.py` on `origin/feature/finetune-prediction` (read-only). The names are exact. All are home minus away unless the name says home or away.

| Group | Count | Exact names (source script) |
|---|---|---|
| Score history | 14 | `history_` + `elo_logit`, `diff_last5_margin`, `diff_last10_margin`, `diff_last20_margin`, `diff_season_margin`, `diff_ewma_margin`, `diff_last10_opponent_adjusted_margin`, `diff_last10_win_rate`, `diff_rest_days`, `diff_back_to_back`, `diff_games_previous3days`, `diff_games_previous7days`, `diff_last10_margin_std`, `diff_shrunk_previous_season_margin` (`experiment_results.py`) |
| Margin ratings | 6 | `margin_rating_rate<r>_retention<k>` for rate 0.025, 0.05, 0.1 and retention 0.5, 0.8: online power ratings (`experiment_margin_ratings.py`) |
| Out players | 4 | `diff_out_count`, `diff_out_historical_points`, `diff_out_historical_rebounds`, `diff_out_historical_assists`: how many players are Out and what they usually produce (`experiment_availability.py`). Doubtful, Questionable and Probable counts are **not** in Set C. |
| Report flags | 4 | `home_report_submitted`, `away_report_submitted`, `diff_report_age_hours`, `diff_unmatched_or_unseen_players` |
| Burden changes | 10 | `diff_<m>_change5` and `diff_<m>_change15` for m in `out_points`, `out_rebounds`, `out_assists`, `out_doubtful_points`, `questionable_points`: today's missing production against the mean of the last 5 and 15 reports (`finetune_availability_deltas.py`) |

**Plain-words idea.** The model asks: how strong is each team, how rested, and how many of their usual producers are missing today compared with their normal?

#### Training spec

| Item | Value |
|---|---|
| ML service call | `POST /train` with `table: game_features`, `target: [home_win]`, `technique: logistic_regression` |
| Parameters | `C = 0.1`. Recency weight needs a new `sample_weight` option in the ML service ([section 6](#6-api-contract)). |
| Tuning grid | C in {0.005, 0.02, 0.1, 1.0}, half-life in {none, 730 days}. 8 settings, 2 folds. |
| Calibration check | Reliability diagram and ECE on both folds, with a bootstrap interval. Fit Platt scaling on fold A validation only if it lowers the fold B log loss. |
| Decision threshold | 0.5 (the round 8 threshold of 0.47 did not hold on the forward season) |

#### Win chance drivers (ML-6, P2)

A logistic model has an exact explanation. For one game, the contribution of a feature is its coefficient times its scaled value. Contributions add in log-odds, not in probability. The screen shows the 5 largest contributions as "rest days: pushes the win chance up (log-odds +0.17)". The ML service returns them for any linear model (`GET /models/{name}/explain`), so the backend does not need to know the maths.

#### Failure modes

| Failure | What we do |
|---|---|
| Probabilities too close to 50% (the Wins view put Boston at 45.1 expected wins when the real result was 56) | Check the reliability diagram. Check that future games use fresh features, not features frozen at the replay date. Section 4.8. |
| The model ignores the coach's plan | By design in M1. It reads the official injury report, but not the locks, the starting five or the minutes. M5 fixes it. The Predict screen says: "The win chance reads the injury report, not your plan." |
| Injury report missing for a team | Flag = 0 and the model uses the base features. The audit counts missing reports per season. |

### 4.4 M2 `player_minutes`: how long will he play?

**Why it matters.** Points equal minutes times a rate. State-of-the-art public work models minutes first (see [appendix B](#appendix-b-state-of-the-art-and-how-we-use-it)). Today the app divides production by "predicted minutes" that is just the last-10 average. That hides the largest source of error.

The question, rows, target, features with sources, baselines, output and fallback are in the [M2 card](#m2-player_minutes-expected-minutes-new-p1). Age was tested with the body group p6 and rejected, so the card leaves it out.

**Technique.** Ridge regression, alpha in {100, 1,000}. Use groups p1, p3, p4 and p5 of [appendix A](#appendix-a-feature-catalogue-tested-on-14-december), the set the experiments recommend for minutes. The M2 card table shows the minutes groups (p3, p5); p1 adds stat history and p4 the opponent.

**Range.** It tells the coach how much to trust a plan that gives a player 36 minutes. The bands use the predicted minutes, never the real minutes.

**Hypothesis to test.** The model beats the last-10 mean by at least 5% MAE, mainly on games with a missing teammate or a back-to-back. If it does not, the Models page says so and the plan keeps the last-10 mean. Public repositories report minutes MAE of about 4.6 to 4.7 against a baseline of about 5.3 (grey literature, see [appendix B](#appendix-b-state-of-the-art-and-how-we-use-it)).

**GA cap rule.** When ranges are on, the cap of a player is the smaller of the max minutes per player and his 90th percentile minutes.

### 4.5 M3 `player_performance`: what does he produce?

The contract is in the [M3 card](#m3-player_performance-stats-per-game-change-p1).

**Changed on 14 December.** The first version of this spec proposed per-minute rates times predicted minutes (2 stages). We tested it. Predicting the total directly was better (2 stages: points MAE +0.016, assists +0.007 on the validation folds). We keep direct totals and give the model more history. The GA gets the value of 1 minute as `predicted total / predicted minutes` from M3 and M2.

**Features.** Groups p1, p3, p4 and p5 of [appendix A](#appendix-a-feature-catalogue-tested-on-14-december). **Technique.** Ridge regression, 1 model per stat, alpha 1,000 (tune in {100, 1,000}).

| Test 2025-26 (inspected) | Points | Rebounds | Assists | Steals | Blocks | Turnovers | Threes | Minutes |
|---|---|---|---|---|---|---|---|---|
| Last-10 average | 4.672 | 1.936 | 1.376 | 0.743 | 0.514 | 0.919 | 0.909 | 5.042 |
| App model (17 features) | 4.643 | 1.932 | 1.371 | 0.735 | 0.529 | 0.898 | 1.010 | 5.600 |
| Ridge, richer features | **4.537** | **1.882** | **1.343** | **0.731** | 0.525 | **0.889** | **0.903** | **4.744** |
| LightGBM, absolute error | 4.498 | 1.856 | 1.312 | not run | not run | not run | not run | 4.642 |

The test row "Ridge, richer features" used all groups p1 to p6 with alpha 1,000. The set p1, p3, p4, p5 was chosen on the validation folds and was not scored on 2025-26.

**Why not LightGBM.** Its MAE is lower because it predicts the median: it is 0.55 points and 0.26 rebounds too low on average. The planner adds expected values, so it needs the mean. Ridge has almost no bias (under 0.05 for every stat, 0.12 for minutes). Show LightGBM as a comparison row only.

**Blocks** are too rare for MAE to judge: the last-10 average wins on MAE by predicting near 0. Report RMSE for steals and blocks (ridge 0.938 and 0.725, app model 0.951 and 0.738).

**Ranges (ML-5a).** 80% ranges from the residual quantiles per prediction decile, calibrated on the previous season. Measured coverage on 2025-26: 0.80 to 0.81 for every stat. Widths: points 14.5, rebounds 6.0, assists 4.1, minutes 15.4. The screen must show that one game is very noisy.

**Defence (ML-9).** Steals and blocks now come with M3 at no extra cost, so the AHP can use 5 criteria. The 7 December meeting said "not now": decision 6 in [section 9](#9-open-decisions-and-risks) keeps it in P2.

**ML service change.** Allow 1 model per stat, or keep multi-output ridge with all features. No new technique is needed.

### 4.6 M4 `availability`: will he play?

The contract is in the [M4 card](#m4-availability-chance-to-play-change-p0).

**Rewritten on 14 December from experiments.** Three changes, all with data we already have.

**1. Fix who gets a row (P0).** Use every player whose last game was for this team within 30 days, plus every player on the team's injury report before 00:00 US Eastern of game day (the exact rule is in the M4 card). This covers 98.6% of real appearances, in 296,000 rows from 2018-19. The share who play is 0.63, not the 0.8 of the app today, so the new log loss cannot be compared with the old 0.338.

**2. Count team games, not only listed games (P0).** The app's history skips games where the player has no box score row. Add share played, minutes, share with 20 or more minutes, starts and missed streak over the team's last games.

**3. Add the injury status (P0 after the audit).** 30 features in total: the 9 of today, the team-game history, status flags, "no report", the number of Out teammates and the change of status.

| Test 2025-26 (inspected), "played" | Log loss | AUC |
|---|---|---|
| App features (9), app population (stored model, Models page today; other rows, so not comparable) | 0.338 | 0.851 |
| App features (9), new population | 0.434 | 0.871 |
| Plus team-game history (19) | 0.385 | 0.893 |
| 30 features, report before 00:00 of game day | 0.318 | 0.928 |
| 30 features, report 90 minutes before tip | **0.228** | **0.963** |
| 30 features, report 60 minutes before tip | 0.213 | 0.967 |

**The cutoff matters more than any feature.** Moving from midnight to 90 minutes before tip gives 28% more player statuses, and about 31% of statuses differ. Coaches and fans know these reports before the game, so this is not leakage. Use 90 minutes before tip: 60 adds little. **Train and serve with the same cutoff.**

**What our own injury files say** (report before 00:00, then 90 minutes before tip):

| Status | Did not play | Read it as |
|---|---|---|
| Out | 98.9%, then 99.85% | Certain |
| Doubtful | 94%, then 98% | Almost certain |
| Questionable | 50%, then 50% | A coin flip: show both plans (DEC-10) |
| Probable | 13%, then 10% | Very likely to play |

**Technique.** Logistic regression, C in {0.01, 0.1, 0.3, 1}. **Baseline.** The constant base rate and the 9-feature model. **Threshold.** The Doubtful badge at 50% stays and becomes a setting. Probabilities are well calibrated in the experiments (checked in 6 bins with the LightGBM model): show the reliability diagram for the logistic model too.

**Not useful (tested).** Injury reason text, age, workload, position and month each add less than 0.001 log loss.

**Comparison row (P2).** LightGBM reaches 0.192 at 60 minutes against 0.210 for logistic regression with many features, so interactions exist. `HistGradientBoostingClassifier` from scikit-learn is the natural test in the ML service. Not run.

**Two more targets from the same features (ML-10, P2).** Chance of 20 or more minutes (test log loss 0.281 at 90 minutes) and chance to start (0.175). They help the Predict screen show the likely starters of the opponent.

**Honest limits.** Box scores cannot predict a new injury. We make no causal claim about rest or load. Yu and Hu (2026) warn that workload models mislead because healthy players log more minutes. The model says "likely to play", not "should rest". The report times have no time zone in the data: they behave like US Eastern, which is an inference.

The experiments kept only games that also have a report 60 minutes before tip, also for the midnight row, so the midnight numbers are slightly optimistic. Position and height come from a static player table.

**Coverage.** Every regular season game from 2019-20 has a report (1 missing in 2023-24). 2018-19 has 788 of 1,230. From 2018-19 to 2020-21 there are only 3 reports a day (13:00, 17:00, 20:00). Player ids match for 97% to 100% of rows.

### 4.7 M5 `game_result_roster`: a win chance that sees who plays (P2)

**Why.** M1 reads team averages. It cannot see a trade, a returning star or a team that rests its starters. The 7 December prep calls this the blind spot of the season-level features: tank or compete and the trade evaluator need a model that reacts to the roster.

**Idea.** Build a roster strength number for each team before each game:

```
roster_strength(team) = sum over players of  P(plays) x expected_minutes x rating  /  240
rating = M3 predicted total / M2 predicted minutes, for points, rebounds and assists (3 separate features, no AHP weights)
```

Add `diff_roster_strength` (home minus away) and `diff_roster_strength_vs_usual` (today's roster compared with the team's own average roster) to M1. Fit the same logistic model.

**Leakage care.** Every input of `roster_strength` for a game in season s comes from M2, M3 and M4 fitted on seasons before s, with features from earlier days. Real minutes and real participation are never used. M5 trains on 2020-21 and later. The 3 roster features (points, rebounds, assists) enter separately, so the AHP profile never changes the win chance. We compare M5 with Set C, not with Set A. We run an ablation (remove the feature) to test usefulness. Set C already carries Out counts, so expect a small gain.

**Success test.** The validation log loss of M5 is below M1 by at least 0.002 on both folds, and the effect of a star being Out is in the right direction and size. If not, we keep M1 and use the "plan value" bridge for trades ([section 5.6](#56-trade-evaluator-dec-8-dec-9-p1)).

**Fallback without a new model.** The 7 December prep suggests shifting the scoring inputs by hand. That is an assumption, not a result. We label it so.

### 4.8 S1 season simulation

**Purpose.** Turn game win chances into the distribution of final wins, then into playoff, play-in and lottery chances. It supports the Wins view and the Strategy page.

**Today.** One team. Exact Poisson-binomial distribution plus 10,000 simulated seasons. Takes about 2 minutes. Assumes independent games and fixed chances.

**Spec.**

| Step | Rule |
|---|---|
| Fixtures | P1: the remaining games of our team. P2: all remaining games of all 30 teams. Both from the schedule file. |
| Win chances | M1 for each remaining game, with features built from games before the replay date. Cache per replay date. |
| Team-strength uncertainty | For each simulated season, add one random shift to each team's logit: `shift ~ Normal(0, sigma_d)`, where d is the replay date bucket (game 0, game 30, game 55). Choose `sigma_d` on 2023-24 with the fold A model (trained before 2023). Report coverage on 2024-25 with the fold B model (trained before 2024). Never simulate a season the model was trained on. |
| Injury features of future games | For every game after the next one, set the report flags to "not submitted" and every count and burden change to 0, as the model sees a team that filed no report. Only the next game uses its real pregame report. Test: the simulated wins do not change when later report rows are deleted. |
| Joint games (P2) | One game moves both teams. A simulated result counts for both. |
| Standings | P1: our seed and league rank come from our simulated final wins, with the rule of [Q8](#93-settled-questions). P2: conference table, seeds 1 to 6, play-in seeds 7 to 10. Skip the full tie-break rules and say so. |
| Lottery | Public odds table in `backend/config.yaml`. Values checked on 14 December ([decision 10](#91-decisions-taken)). |
| Runs | 10,000 simulations with a seed. Report the seed. |

**Backtest (new, P1).** Tune `sigma_d` on 2023-24 (fold A model). Report on 2024-25 (fold B model) for 3 replay dates (game 0, game 30, game 55): the share of the 30 teams whose real final wins fall in their 90% interval, the mean absolute error of expected wins and the CRPS. With 30 teams per date the coverage has a standard error of about 5 points, so we report it with that caveat. The finetune branch measured 4.68 and 4.22 wins of error with a different method (daily refreshed game chances over the full 2025-26 season, not a simulation from a replay date). Do not put those numbers in the same table.

**Why the shift matters.** Today the interval for Boston from game 0 was 38 to 52 wins and the real total was 56. With independent games the interval is too narrow. The shift and fresh features fix the cause and the backtest proves it.

**Tank or compete.** Needs the effect of "tank" on win chances. The first version compares 2 fixed strategies at 1 replay date. See [section 5.5](#55-tank-or-compete-dec-7-p1).

### 4.9 Evidence package (ML-2, P0)

The AAUTIA (machine learning course) slides grade the procedure more than the number of models. The package below shows our procedure. Each item becomes one tab or card on the Models page ([section 7.8](#78-models-page-models)).

| # | Evidence | What it shows | How |
|---|---|---|---|
| 1 | **Baselines in the same table** | How much the model adds. M1: "home wins", Elo. M2: last-10 minutes. M3: last-10 average. M4: "always plays". | Backend computes each baseline on the same rows and metrics. |
| 2 | **Time-ordered tuning** | We chose the penalty, not luck. | 2 folds, grid, 1 table, 1 curve of validation error against the penalty. Refit the imputer and scaler in each fold. |
| 3 | **Leakage tests** | No feature sees the game it predicts. | (a) Recompute every feature after deleting all results of the game day and later days. No feature value may change (the finetune branch has this test). (b) Recompute the injury features after deleting every report row stamped on or after the game day. No value may change. (c) Shuffle the target as a pipeline check only: the AUC must fall to about 0.5. (d) Compare a random split with the season split, to show how much a random split would inflate the score. |
| 4 | **Calibration** | The 70% means 70%. | Reliability diagram with 10 bins, ECE, Brier decomposition. |
| 5 | **Classifier charts** | Trade-offs at a threshold. | Confusion matrix at the chosen threshold, ROC curve, precision-recall curve. |
| 6 | **Residuals** | Where the regressors fail. | Residual against predicted value and against date. A learning curve (error against training seasons) and a list of the 10 worst errors with their cause. They also justify the ranges. |
| 7 | **Feature group ablation** | Which inputs pay. | Add groups in order: score history, margin ratings, Out players and report flags, burden changes. Show validation log loss at each step. |
| 8 | **Comparison rows** | Linear is a fair choice. | Show round 7 results (the 40-feature `score_injury` set, not Set C): logistic 0.597, CatBoost 0.605, histogram boosting 0.606, extra trees 0.610 (validation log loss). No new training. |
| 9 | **Paired intervals** | Which gaps are real. | Block bootstrap over game days, 2,000 resamples, seed 42. |
| 10 | **Forward holdout panel** | The clean test. | The one-shot result on the 160 games of 2026-27, with its interval and the frozen specification. |
| 11 | **Rolling error in the app** | Live honesty. | The Errors view on the Season page (exists). |

**Where the evidence comes from.** P0: a backend script writes one evidence file per model, and the backend serves it at `GET /training/models/{name}/evidence`. The script may call `POST /training` many times with different names. P2: the ML service gets the generic `POST /tune` and `GET /models/{name}/evaluation` ([section 6.2](#62-ml-service-port-8001)). The basketball baselines always come from the backend.

### 4.10 Targets and acceptance

A number is a target when we can check it. Each row says what we do if we miss it.

| Model | Metric | Today | Target | If we miss |
|---|---|---|---|---|
| M1 | Validation log loss, fold B (2024-25) | 0.6155 | At most 0.595. Mean of 2 folds at most 0.600. | Use Set B (46 features, log loss 0.603) and say injury data failed the audit |
| M1 | Forward holdout log loss against Elo | Not run in the app | Lower than Elo, point estimate | Report the interval and say the sample is small |
| M1 | ECE on both folds | Unknown | The interval includes 0.03 or less. Log loss decides. | Add Platt scaling if it lowers fold B log loss |
| M2 | Minutes MAE against last-10 | Measured 4.74 against 5.04 (5.9% better) | At least 5% better in the app | Keep the last-10 minutes |
| M3 | Points MAE against last-10 | Measured 4.54 against 4.67 (2.9% better) in experiments, 4.64 in the app | At least 2% better in the app | Report honestly. Keep the model. |
| M3 | 80% range coverage on test and forward holdout | None | 76% to 84% | Widen the band quantiles and say so |
| M4 | Log loss on the new population, test 2025-26 | 0.434 with today's features | At most 0.33 with the midnight report, at most 0.25 with the report 90 minutes before tip | Keep the midnight rule and report the gap |
| M5 | Validation log loss against M1 | No model | At least 0.002 lower on both folds | Drop M5. Use plan value for trades. |
| S1 | 90% interval coverage of final wins, 2024-25, 3 replay dates | Not measured | 80% to 98% | Report the coverage and the CRPS. Do not retune on 2024-25. |
| All | Leakage tests (a) and (b) | Not run | Zero changed feature values | Block the release. Find the leak. |

### 4.11 ML risks

| Risk | Chance | Effect | Response |
|---|---|---|---|
| The injury timestamps leak the game outcome | Medium | Inflated score | Midnight rule, audit counts, leakage test, forward holdout |
| M3 gain over the last-10 average is small (2.9% points MAE) | Medium | Weak slide in the demo | State it. Show the minutes gain (5.9%) and that planning needs the combination. |
| Test season reuse | Certain | Optimistic test numbers | Label "inspected". Use the forward holdout. |
| The ML service loads the model file on every call (checked: `ml/src/routes/models.py` reads `model.joblib` on each predict; `store.py` caches nothing) | Certain | Slow predictions | Cache the loaded model in memory |
| Backend turns an ML 400 into a 500 | Certain | Confusing errors | Map ML 400 to an `InvalidDataError` (422) |
| A retrain replaces a model while the cache holds old values | Medium | Stale numbers | Clear the request cache after `POST /training` |
| Artifacts missing (the old `model.joblib` files are not on disk) | Certain | Old scripts do not run | Retrain from the app. Do not depend on report artifacts. |

### 4.12 Play-by-play player ratings (RAPM): tested, not used

Regularised adjusted plus-minus rates each player from the score change while he is on court. We built it with ridge regression on 181,900 stints and tested it as a win model input, trained on 2023-24 only (2021-22 has no usable stints).

| Features | Log loss 2024-25 | Log loss 2025-26 |
|---|---|---|
| Elo | 0.6136 | 0.5980 |
| Player ratings alone | 0.6465 | 0.6558 |
| Elo and player ratings (3 variants) | 0.6135 to 0.6136 | 0.5985 to 0.5988 |

It adds nothing to Elo, and a player's rating changes a lot between seasons (correlation 0.38). **Do not add it to any model.** Say so in the paper: it is a negative result with a clear test.

**No new data sources.** Betting odds would raise the win model, but the project predicts from basketball data, and the market is our benchmark ([appendix B](#appendix-b-state-of-the-art-and-how-we-use-it)), not an input. Tracking data and salaries are not needed for the P0 and P1 features.

## 5. Decision spec

The decisions turn predictions into advice. There are 3 levels. Each level has 1 main method.

| Level | Decision | Method | Inputs | Output |
|---|---|---|---|---|
| Season | Tank or compete. Trade or not. | Season simulation plus expected value | Win chances of all games, plan value | A recommendation with ranges |
| Game plan | Starting five and minutes | GA (genetic algorithm) | M2, M3, M4, AHP weights, locks | Plan with value and limits check |
| Substitutions | Who plays in each 4-minute block | MDP (Markov decision process) | The GA plan, M3 rates, AHP weights | A grid of 12 blocks and an expected value |

### 5.0 Decision card

One table per decision. Details and evidence follow in 5.1 to 5.7.

| Field | Game plan (GA, DEC-2) | Substitutions (MDP, DEC-3) | Tank or compete (DEC-7) | Trade (DEC-8) | Coach priorities (AHP, DEC-1) |
|---|---|---|---|---| ---|
| Status, priority | Change, P0 | Change, P0 | New, P1 | New, P1 | New, P0 |
| Who decides | Head coach, before the game | Head coach, before and during the game | General manager | General manager | Head coach, before planning |
| What is decided | Who plays, which 5 start in which slot, minutes of each | Which 5 are on court in each of the 12 blocks of 4 minutes | Compete or tank from the replay date | Make the trade or not | The weight of points, rebounds and assists (steals and blocks in P2) |
| Choices | Per player: bench, play 8 to cap minutes in steps of 4, or start in slot G, F or C with 20 to cap minutes | A lineup of 5 per block that spends each player's minutes of the quarter | 2 strategies | 1 trade (players out, players in) against no trade | 1 of 4 ready profiles, or custom pair comparisons on the 1 to 9 scale |
| Limits | 240 minutes, 8 to 10 players, starters 2 G, 2 F, 1 C, cap 36 (28 tired), starter at least 20 | The GA minutes per player, split by quarter; 5 on court; state cap 50,000 | None beyond the league rules in config | Our roster keeps at least 8 players with a prediction | Consistency ratio under 0.1 |
| Objective | Maximise the sum of value per minute times minutes, with position fit and diminishing returns | Maximise the expected sum of block rewards minus substitution cost | Maximise `P(playoffs) x V_playoff + sum of P(pick) x V_pick` | Higher plan value (first version) | None: a weight step, not a solver |
| Inputs | M2, M3, M4, AHP weights, locks, parameters | The GA plan, M3 rates, AHP weights, context model, parameters | S1, a tank shift range, the goal ratio | M2, M3, M4 for both rosters, the GA | Pair judgements; league average per-minute rates of the training seasons |
| Locks and overrides | Free, Starter or Out per player | Context picker; in-game replan (P2) can mark a player Out or Limited | Goal ratio, tank strength | Players out and in | Profile choice |
| No solution | `lock_error` with the reason (as built): a Starter lock on a player with no prediction, more than 5 Starter locks, fewer than 8 players not locked Out, a Starter who cannot play the starter minimum, or fewer than 5 players allowed to start. The card shows "No plan" and the reason. If the GA ends with a plan that breaks a limit, `feasible` is false and the card shows "Breaks a limit" in amber. | State cap reached: retry with the 9, then 8 players of most minutes, and list the dropped players. Still too large: "No MDP plan" with the message. No GA plan: "Plan the game first". | Fewer than 1 remaining game: "Season over" | Roster under 8 after the trade: rejected with the reason | CR of 0.1 or more: Apply is disabled and the previous weights stay |
| How it is explained | Value, "Meets all limits" badge, off-position badges, convergence line, 10-seed spread, comparison with rule plans, contingency lines | Grid with entry cells, expected value, states and solve time, context picker | Both expected values, place chances, a range over tank strength, "model estimate" label | Before and after plan value, starters and minutes, "estimate" label | Weight bars, CR and a "Consistent" badge |
| Acceptance | Within 1% of the exact optimum on the fixed test problem (DEC-13). Same seed gives the same plan. A lock is always respected. | Every lineup has 5 players. Each player's total minutes equal the GA plan. Same input gives the same grid. | Recommendation changes only when the values or the shift change. The seed is shown. | Removing and adding the same player gives the same plan value | The ready profiles give the weights and CR of the table in 5.1. Weights sum to 1. |

### 5.1 Player value with AHP (DEC-1 P0, DEC-6 P1)

**Problem today.** The GA and the MDP value a player as `1.0 x points + 1.2 x rebounds + 1.5 x assists`. Nobody can say where 1.2 and 1.5 come from. A professor will ask. The same weights are copied in 2 places in the code.

**Fix.** The coach states priorities. AHP (analytic hierarchy process) turns them into weights.

| Step | Rule |
|---|---|
| 1. Pairs | The coach compares criteria in pairs on the Saaty scale from 1 (equal) to 9 (extreme). Example: "rebounds matter 3 times more than assists". |
| 2. Weights | Normalise each column of the comparison matrix, then average each row. The result is one weight per criterion. The weights sum to 1. |
| 3. Check | Compute the consistency ratio (CR) with Saaty's random index (0.58 for 3 criteria, 0.90 for 4, 1.12 for 5). If CR is 0.1 or more, the app asks the coach to revise. |
| 4. Normalise stats | Divide each predicted per-minute stat by its league average per minute over the training seasons. Then 1.0 means an average player. |
| 5. Value | `value per minute = sum of (weight x normalised rate)`, then times chance to play. |
| 6. Scale | The GA and the MDP use `value per game = value per minute x 48`. The MDP substitution cost is a share of the mean block value: `cost = 0.15 / 30 x mean value per game` by default, so the default keeps today's balance. Without this step the cost of 0.15 would swamp the reward and the MDP would stop substituting. |

**Profiles.** The app ships 4 ready profiles and a custom one:

| Profile | Pair comparisons | Weights (points, rebounds, assists) | CR |
|---|---|---|---|
| Scoring | Points 3x rebounds, points 2x assists, assists 2x rebounds | 0.54, 0.16, 0.30 | 0.01 |
| Rebounding | Rebounds 3x points, rebounds 3x assists, points = assists | 0.20, 0.60, 0.20 | 0.00 |
| Balanced | All equal | 0.33, 0.33, 0.33 | 0.00 |
| Playmaking | Assists 3x points, assists 3x rebounds, points = rebounds | 0.20, 0.20, 0.60 | 0.00 |
| Custom | The coach sets the pairs | Computed | Computed. Rejected if 0.1 or more. |
| Contradictory (teaching example only) | Points 3x rebounds, rebounds 3x assists, assists 3x points | 0.33, 0.33, 0.33 | 1.15, rejected |

**MDP link.** The profile the coach picks (default Balanced) sets the base value in the GA and the MDP. The context bonus also comes from the AHP weights: in the rebounding context each player gets 0.4 times (his value under the Rebounding profile minus his value under the Balanced profile). The playmaking context does the same with the Playmaking profile. The balanced context has no bonus. The factor 0.4 is today's constant and an assumption.

**Trade-off plot (DEC-6).** Run the GA once for each of the Scoring, Rebounding and Balanced profiles. Plot the 3 plans on 2 axes, for example total production against rest for tired players. Grey out any dominated plan. Mark the ideal point (the best value of each axis alone). This covers the multi-objective half of the course with no new solver. We state that it is a weighted-sum method, not full multi-objective search.

**Honest limits.** We use the criteria level of AHP only. We have no short list of alternatives to rank, because the GA builds the plan. TOPSIS is dropped. Defence is not a criterion until ML-9.

### 5.2 Game plan with the GA (DEC-2, P0)

**Problem.** Choose, for 1 game, which players play, which 5 start and how many minutes each gets. Total 240 minutes.

**Formulation.** The backend builds the problem. The decisions service solves it without knowing basketball.

| Part | Rule |
|---|---|
| Item | One player who has a prediction, an earlier game and expected minutes above 0 |
| Options of a player | `bench` (value 0). `play_<m>` for m from 8 to the cap in steps of 4 minutes. `start_<slot>_<m>` for slot G, F or C and m from 20 to the cap. |
| Value of an option | `value per minute x m` for `play`. Times the position fit for `start` (1.0 on position, 0.8 off position). |
| Diminishing returns (new) | The k-th 4-minute block of a player is worth `(1 - rho)^(k-1)` of the first. Default `rho = 0.04`. `rho = 0` gives the straight-line value. |
| Cap | 36 minutes. 28 minutes for a tired player. |
| Limits | Minutes total = 240. Players 8 to 10. Starters: 2 G, 2 F, 1 C. |
| Locks | Out: bench only. Starter: start options only. A player under 50% to play cannot start unless locked as Starter. |
| Fitness | Value minus a penalty (1,000) times the distance outside the limits |

**GA settings.** Population 50, 40 generations, tournament 3, 2 elites, uniform crossover, mutation rate 0.10, seed 42, with the repair step. Today the app uses population 100, 300 generations and mutation 0.05. The settings live in `backend/config.yaml`, and the Parameters drawer can override them for a request.

**GA quality: measured on 14 December (DEC-13, P0).** We built 40 team-game problems from real 2024-25 rosters (player values from last-10 averages, not from the app models) and solved each one exactly with dynamic programming, used as a test tool only.

| Solver | Mean distance below the true best | Worst case | Finds the best plan | Time |
|---|---|---|---|---|
| GA as in the app (100 x 300), 20 problems | 6.0% (4.0% with diminishing returns) | 18% | 0 of 20 | 1.4 to 1.6 s |
| Greedy repair only, no evolution | 4.2% | 15% | 6 to 8 of 40 | under 0.01 s |
| GA with a repair step, 50 x 40 | 0.05% | 1.8% | 36 to 37 of 40 | 0.13 s |
| GA with a repair step, 100 x 100, mutation 0.10 | 0.00% | 0.00% | 40 of 40 | 0.8 s |

**Why the current GA fails.** A random crossover or mutation almost always breaks the 240-minute total, so the penalty kills good genes. More population with more mutation made it worse.

**Fix (behaviour).** After each crossover and mutation, the plan is moved back inside the limits before it is scored: 5 starters in the right slots, 8 to 10 players, 240 minutes, each change chosen to lose the least value. The search stays a GA. The decisions service does this without basketball names (below). The app problem, its option values and the seed stay the same. Acceptance: the B-02 line of the [build checklist](#85-build-checklist).

**Generic repair, tested.** The repair does not need basketball rules. While a plan breaks a limit, take the single option change that reduces the distance outside the limits the most, and break ties by value. We added this to the GA class of the decisions service and ran 16 of the problems (3 seeds, with diminishing returns):

| Setting | Mean distance below the true best | Worst case | Time |
|---|---|---|---|
| Today (100 x 300, no repair) | 4.0% | 10% | about 1.5 s |
| Generic repair, 30 x 20 | 0.49% | 2.0% | about 1.5 s |
| Generic repair, 50 x 40 | 0.06% | 0.7% | about 7 s on a loaded machine |

Use 50 x 40. The 7-second run above was on a loaded machine with an unoptimised repair; the target is under 2 seconds per plan (proposed). If it stays slower, use 30 x 20 ([Q6](#93-settled-questions)).

**For the paper.** This is a strong result: a measured failure, a standard fix (memetic algorithm with a repair operator) and an exact yardstick. An exact method exists for this problem. We keep the GA because the course asks for it and because it also handles limits that do not fit a small state, such as pair synergies. Say this openly.

**Changes to the GA (small).**

1. Return the best plan ever found, not the best of the last generation. Elites protect most of the time, but not always.
2. Report stability. Run 10 seeds. Show the mean and spread of the best value and how often the plan is feasible. This answers "is the GA reliable?".
3. Keep the convergence history for the screen (exists as `history`).

**Fixes in the plan inputs.**

| Issue | Fix |
|---|---|
| "Tired" rarely fires on minutes. Today a player is tired when he played yesterday (back-to-back) or has 100 or more minutes in his last 3 games within 7 days. Few players reach 100. | Proposal: keep the back-to-back rule. Replace 100 with the 95th percentile of minutes in the last 3 games over the training data. Show the rule in the Parameters drawer. |
| Production weights exist in 2 places (`rotation.weights` in `backend/config.yaml` and the plan code) | One source: the AHP profile |
| Doubtful players got minutes in old versions | Value is times chance to play (already fixed) |

**Output** (the plan response; field names as built, new fields marked):

| Field | Meaning |
|---|---|
| `lock_error` | Text when the locks cannot be met (for example 6 players locked as Starter). Then `plan` is empty. |
| `players` | Each player of the problem: id, name, position, production, availability, predicted minutes, value per minute, tired, can start |
| `plan.starters` | 5 rows of player and slot (G, F or C) |
| `plan.minutes` | Player and minutes, steps of 4 |
| `plan.objective` | The plan value (sum of option values) |
| `plan.feasible` | True when every limit holds |
| `plan.seconds`, `plan.history` | Solve time and best value per generation |
| `limits` | The limits used (total, min and max per player, rotation size, tired cap, starter minimum, step) |
| `seeds` (New) | With 10 seeds: mean, spread and share feasible of the best value |
| `contingencies` (New, DEC-10) | For each Questionable or Doubtful player: the plan without him and the value change |
| `rule_plans` (New, DEC-5) | Value of Top 5, Equal and Predicted minutes under the same limits |

**Contingency plans (DEC-10, P1).** A plan uses the chance to play, but on game night the player either plays or does not. For each player listed Questionable or Doubtful, run the GA once more with that player Out. The card shows: "If Brown sits: Pritchard starts, value 137 (minus 6)". This costs one extra GA run for each doubtful player and no new method. It is the most useful thing a coach can read an hour before tip-off.

**Robust plan option (DEC-11, P2).** The value of a player minute becomes `expected value - lambda x spread`, where the spread comes from the stat ranges (section 4.5). `lambda = 0` is the normal plan. A higher `lambda` prefers steady players. The GA does not change. The idea follows robust optimisation (Bertsimas and Sim 2004).

### 5.3 Substitutions with the MDP (DEC-3, P0)

**Problem.** The GA gave minutes. The MDP says when each player enters and leaves.

**Model (as built).**

| Part | Rule |
|---|---|
| Horizon | 12 blocks of 4 minutes (3 blocks per quarter) |
| State | Block, blocks left in this quarter per player, streak on court per player (capped at 3), previous lineup, context |
| Context | Balanced, playmaking, rebounding. Persistence 0.6, each other 0.2. |
| Action | A lineup of 5 players that spends the quarter budgets. Block 0 is the starters. |
| Reward per block | Today: `sum of (value + context bonus) x max(0, 1 - 0.08 x streak) x 4/48` minus 0.15 per player entering. Proposed change in the table below. |
| Solve | Exact backward recursion with memory. No discount. Terminal value 0. |
| Cap | 50,000 states. Over the cap, the service says so. |

**Changes (small).**

1. **Show all 3 contexts.** The backend already returns one path per context. The screen shows a context picker.
2. **Context-adaptive policy.** The coach marks the real game context at a block. The screen looks up the next lineup of that context. This is the policy, not one fixed path.
3. **Fallback on the state cap.** If the cap is exceeded, retry with the 9 players of most minutes, then with 8. Say which players were dropped.
4. **Bonus from AHP.** Today the bonus is 0.4 times the predicted assists (playmaking) or rebounds (rebounding). New: the bonus is the value difference between profiles ([MDP link in 5.1](#51-player-value-with-ahp-dec-1-p0-dec-6-p1)), so it is on the same scale as the base value.
5. **Measure the claim "MDP beats fixed".** The built app shows a gain of about 0.50 over the fixed timeline for one game. An older script version showed no gain. We run the comparison on 20 games and report the mean gain and its interval. If the gain is zero on most games, we say so.

**Play-by-play evidence (14 December).** We rebuilt 5-man stints from the play-by-play of 2020-21 and 2022-23 to 2024-25 (minutes match the box score within 1 minute for 99.6% of player-games).

| Setting | What the data says | Change |
|---|---|---|
| Fatigue 0.08 per block on court in a row | Not supported. Production per minute rises with stint length (1.00, 1.08, 1.15), because coaches remove players who play badly. The data cannot measure fatigue within a stint. | Replace with a penalty of 0.015 per block already played in the game (try 0 to 0.03). The data shows about -1.5% per block, still confounded. Label it an assumption. |
| Context persistence 0.6 | Too high for balanced, playmaking and rebounding: the next block is the same kind no more often than chance (0.344 against 0.337). Score states (lead 6 or more, close, trail 6 or more) persist at 0.75. | DEC-14, P2: change the contexts to score states. Until then say the 3 contexts are coach scenarios, not forecasts. |
| Substitution cost 0.15 | Cannot be measured. Coaches bring in about 2.3 players per block (about 28 per game). | Calibrate the cost so the MDP makes about that many changes. |
| Foul trouble (DEC-15, P2) | A starter has a foul problem in 1.3% to 8.7% of blocks. After a second foul in quarter 1, a starter plays 21% of the rest of the quarter, against 53% for others. | Rule: warn and offer the replan |
| Blowouts (DEC-15, P2) | The margin is 20 or more points in 0% of blocks early and 20% by block 11. Starters play 62% of quarter 4 minutes in close games and 19% when the margin is 25 or more. | Scenario button "blowout: rest starters" |

**Typical coach baseline (DEC-16, P2).** Starters play blocks 1 and 2, sit around minute 8, return in quarter 2. The median starter stint is 6.5 minutes and the median reserve stint 4.3. Compare the MDP plan with this pattern, not only with a fixed timeline.

**Honest limits.**

- The budgets come from a greedy timeline, so the MDP does not choose the minutes per quarter.
- Fatigue and substitution cost are modelling choices. Play-by-play data cannot measure them (table above). The Parameters drawer shows a sensitivity chart (P2): expected value for fatigue from 0 to 0.03 per block played.
- The MDP is not in the PLNTDIA (planning and decision course) slides. We justify it as sequential decision making under uncertainty, the reinforcement learning idea of AAUTIA lecture 1, and cite Hughes (2017) and Sandholtz and Bornn (2020).

### 5.4 Live replan (DEC-4, P2)

**Need.** During a game the coach sees an injury or foul trouble. The app replans the rest of the game.

| Input | Meaning |
|---|---|
| From block | The current block t (0 to 11) |
| Current lineup and streaks | What is on the court now |
| Changes | Players out for the game, players with a minutes cap, a forced context |
| Remaining budgets | Blocks left per player per quarter |

The backend rebuilds the MDP from the state at block t with the new limits and returns the lineups for blocks t to 11. The solve is smaller than the full game because the horizon is shorter. Use the same state cap.

**Screen.** The Substitutions card has an "In-game replan" button: pick the block, mark a player Out or Limited, then see the new grid with the changed cells highlighted.

### 5.5 Tank or compete (DEC-7, P1)

**Question for the general manager.** At this point of the season, should we try to win now or lose on purpose for a better draft pick?

**Honest framing.** This is a decision under risk. We know the probabilities (win chances), so expected value fits. We keep it to 2 strategies at 1 replay date in the first version.

| Step | Rule |
|---|---|
| 1. Baseline | Simulate our season from the replay date (S1; all 30 teams in P2). Output: the chance of each seed, play-in, playoffs and each lottery place for our team. |
| 2. Compete | Use the win chances as they are. |
| 3. Tank | Bench the stars in the GA plan. Take the drop in predicted team production. Convert it to a lower win chance for our remaining games. With M5 this is automatic. Without M5, shift the scoring inputs (points for and margin together) and show a range of shifts. |
| 4. Value | `value = P(playoffs) x V_playoff + sum over picks of P(pick) x V_pick`. The general manager sets `V_playoff` and `V_pick` with one ratio: "a playoff berth matters 3 times more than a top-5 pick". With 2 criteria AHP reduces to this single ratio and CR is always 0, so we do not call it AHP here. |
| 5. Recommend | Pick the strategy with the higher expected value. Show both values with the shift range. |

**Rules from the league.** The lottery odds table and the trade deadline date live in `backend/config.yaml`. Since 2019 the 3 worst teams each have 14% for the first pick, 4 picks are drawn and the worst team falls at most to 5th. The 14 lottery teams include the play-in losers. Checked on 14 December; the 2027 change is in [decision 10](#91-decisions-taken).

**Cost.** The biggest cost is the win chances of all remaining games of all teams. Compute once for each replay date and store the result.

**Limits we state.** The effect of "tank" is an assumption. We have no salary data, no standings tie-break rules and no schedule changes. The page says "model estimate" on every number.

### 5.6 Trade evaluator (DEC-8, DEC-9, P1)

**Question.** If we trade players out and bring players in, what changes?

**First version (plan value).** This needs no new model.

| Step | Rule |
|---|---|
| 1. Build | The user picks players out of our roster and players in from another team. No salary check. |
| 2. Predict | Run M3, M2 and M4 for the new roster. Players with fewer than 5 earlier games on the new team use their own games before the trade. |
| 3. Plan | Run the GA with the old and the new roster. |
| 4. Compare | Plan value, starting five and minutes, before and after. |

**Second version (wins).** With M5, compute the win chance of each remaining game with the new roster and rerun S1. Show the change in expected wins with a range. Without M5, use the margin shift from section 5.5 and label it as an assumption.

**Calendar marker (DEC-9).** Detect mid-season team changes in the player-game table. Show the trade deadline and the real trades of the chosen team on the season calendar. This is cheap and shows well.

**Limits we state.** No salary matching. No pick values. A team change can be a trade, a release or a signing. The page labels every number as an estimate.

### 5.7 Evidence for the decisions (DEC-5, P0)

An examiner asks 3 questions. Each has a test.

| Question | Test | Report |
|---|---|---|
| Is the GA plan good? | Compare the plan value with 3 rule plans: **Top 5 play most** (the 5 best players get 36 minutes, the next 3 share the rest), **Equal minutes** (240 divided over 9 players), **Predicted minutes** (M2 minutes, a coach-like default). Same constraints. | Plan value of each, on 20 games |
| Is the GA stable? | Run 10 seeds | Mean, spread, share feasible |
| Does the plan help in reality? | **Realised value backtest.** For each past game, build the plan from predictions made the day before. Score it with a shrunk real rate: `(real production + 10 x predicted rate) / (real minutes + 10)`. Players with no real minutes get their predicted rate. Score the real minutes of the coach the same way. | Mean difference with a block bootstrap interval. Label: "what-if with real production; the coach saw the game, the plan did not" |
| Is the MDP better than a simple order? | Compare MDP, fixed timeline and greedy order over 500 simulated game paths with the same random numbers | Mean gain and interval |

**Decision regret (DEC-12, P2).** For the same past games, build the best plan in hindsight (the GA run on real per-minute production, with the same constraints). Regret is the hindsight value minus the value of our plan, both scored on real production. Report mean regret for our plan and for each rule plan. This measures whether a better model gives better decisions, which a lower MAE alone does not show (Elmachtoub and Grigas). Use it to choose between model versions: a change that lowers MAE but not regret is not worth its code. The hindsight plan is an upper bound that no coach could reach, so read the regret as a comparison between planners.

The realised value backtest has 2 limits. A player given more minutes may produce less per minute (diminishing returns), and a plan cannot change who the opponent plays. We state both.

### 5.8 Decision parameters

Every hand-set number is visible in the Parameters drawer ([section 7.10](#710-parameters-drawer)). The table shows the defaults and the source.

| Parameter | Default | Where | Source |
|---|---|---|---|
| Game minutes | 48 | Backend constant | Rule of the game |
| Team minutes | 240 | `decision.minutes.total` | Rule of the game |
| Min and max minutes per player | 8 and 36 | `decision.minutes` | Basketball judgement |
| Min minutes of a starter | 20 | `decision.minutes.min_starter` | Basketball judgement |
| Max minutes of a tired player | 28 | `decision.minutes.max_tired` | Basketball judgement |
| Tired rule | Back-to-back, or 100 or more minutes in the last 3 games within 7 days (change proposed in [section 5.2](#52-game-plan-with-the-ga-dec-2-p0)) | `decision.minutes.tired_fatigue` | Basketball judgement |
| Rotation size | 8 to 10 | `decision.minutes` | Basketball judgement |
| Starter slots | 2 G, 2 F, 1 C | Constant | Simplification of positions |
| Off-position fit | 0.8 | `decision.off_position_fit` | Assumption |
| Doubtful threshold | 0.5 | `decision.availability_threshold` | Assumption (P2: from cost) |
| Diminishing returns `rho` | 0.04 | New | Assumption, with sensitivity |
| GA population, generations, mutation, penalty | 50, 40, 0.10, 1,000 with the repair step (today 100, 300, 0.05, 1,000) | `decision.genetic_algorithm` | Measured against the exact optimum ([section 5.2](#52-game-plan-with-the-ga-dec-2-p0)) |
| MDP persistence, fatigue, substitution cost | 0.6, 0.015 per block played (today 0.08 per block in a row), 0.15 | `substitutions` | Assumption, with sensitivity |
| MDP state cap | 50,000 | `substitution_mdp.max_states` | Time limit |
| Max blocks in a row on court | 3 | `rotation.max_consecutive_blocks` | Basketball judgement |
| Block length | 4 minutes | `rotation.block_minutes` | Simplification |
| Simulations and seed | 10,000 and 42 | `expected_wins` | Standard |
| AHP profile weights | Table in 5.1 | New | Coach input |

## 6. API contract

The contract has 3 parts: what exists, what changes and what is new. The frontend reads only the backend. The backend reads the ML and decisions services.

### 6.1 Backend (port 8000)

**Exists** (24 routes): `GET /health`, `POST /preparation`, `GET /season/{team}/games`, `GET /season/{team}/roster?before=`, `GET /data/catalogue`, `GET /data/{raw|processed|features}` with `/{name}/summary` and `/{name}/rows`, `GET /season/{team}/win-chance/{game}`, `GET /season/{team}/games/{game}/players`, `GET /season/{team}/games/{game}/box-score`, `GET /season/{team}/prediction-errors`, `GET /season/{team}/games/{game}/expected-wins`, `POST /season/{team}/games/{game}/plan`, `POST /season/{team}/games/{game}/substitutions`, `POST /training`, `GET /training/models`, `GET /training/models/{name}`.

**Changes**

| Route | Change |
|---|---|
| `POST .../plan` | Body adds `profile` (name or weights), `settings` (overrides, including `rho`) and `seeds` (1 or 10 for the stability run) |
| `POST .../substitutions` | Body adds `profile`. Response already has `paths` (one lineup list per context), `block_minutes`, `blocks`, `expected_value`, `states`, `seconds`, `error`. It adds `dropped_players` (state cap fallback). |
| `GET .../players` | Each player adds `minutes_prediction {value, low, high}`, `status` (injury report status), `value_per_minute` (M3 total divided by M2 minutes), `cutoff` (time of the injury report used). Stats keep `spread`. |
| `GET /season/{team}/prediction-errors` | Add pagination or a stored result. First call takes 3.5 minutes. |
| `GET /season/{team}/games/{game}/expected-wins` | Response adds `sigma` and `coverage_note` |

**New**

| Route | Tier | Purpose |
|---|---|---|
| `GET /priorities/profiles` | P0 | The 4 ready profiles with weights and CR |
| `POST /priorities/ahp` | P0 | `{criteria, pairs}` gives `{weights, cr, consistent}` |
| `GET /training/models/{name}/evidence` | P0 | Baselines, tuning table, calibration bins, ROC and precision-recall points, residual summary, leakage test, ablation, comparison rows |
| `POST /training/tune` | P2 | Run a tuning grid in the ML service (P0 uses the evidence script instead) |
| `GET /season/{team}/games/{game}/win-drivers` | P2 | 5 largest contributions to the win chance |
| `POST .../substitutions/replan` | P2 | Body: `from_block`, `lineup`, `streaks`, `changes`. Returns the new grid. |
| `GET /league/{season}/standings?asof=` | P1 | Standings at a replay date, real |
| `POST /strategy/{team}/simulate` | P1 | Body: `asof`, `strategies [compete, tank]`, `shift_range`, `values`. Returns place chances and expected value per strategy. |
| `GET /season/{team}/trades` | P1 | Real mid-season team changes of the team (calendar marker) |
| `POST /trades/evaluate` | P1 | Body: `team`, `out [player]`, `in [player]`, `asof`. Returns the plan before and after, and expected wins if M5 exists. |
| `GET /parameters` | P1 | The defaults and sources of section 5.8. Overrides live in the browser and travel in each request body (`settings`). Stored results are keyed by a hash of the settings. |
| `GET /forward/{model}` | P2 | The forward holdout scores (one-shot result in P0 stored as a file) |

**Error rules.** The backend maps every error class to 1 status. ML 400 becomes 422 (today it becomes 500). The frontend reads the status code, not the message text.

### 6.2 ML service (port 8001)

**Exists:** `POST /train`, `GET /models`, `GET /models/{name}`, `POST /models/{name}/predict`.

**New (generic, no basketball):**

| Route | Purpose |
|---|---|
| `POST /train` option `sample_weight` | Per-row weight (recency, or minutes). A column name in the table. The service divides the weights by their mean over the training rows of each fit, so C means the same in every fold. The backend computes the age from the last training day of each fold. |
| `POST /train` option `imputer` | `mean` (default), or `median` with missing flags. Needed to reproduce Set C. |
| `POST /train` option `per_target` | One ridge model for each target (section 4.5). |
| `POST /tune` (P2) | `{base request, grid, folds}`: time-ordered folds, refit imputer and scaler in each fold, returns a table and the best setting |
| `GET /models/{name}/evaluation` (P2) | Confusion matrix, ROC and precision-recall points, calibration bins, residual summary, for validation and test |
| `GET /models/{name}/explain?row=` | Coefficient times scaled value for each feature (linear models only) |
| `POST /models/{name}/predict` | Keep the model loaded in memory. Return `quantiles` for a regressor when the model stores residual quantiles. |

### 6.3 Decisions service (port 8002)

**New for DEC-13:** the settings get `repair: true`. The request does not change otherwise.

`POST /genetic-algorithm` stays. Add `seeds: [..]` to the settings to run several seeds in one call and return one result per seed. Add `best_ever` to the response.

### 6.4 Data contract per screen

What each screen reads, from which backend request, and what each field means. Field names in plain text are as built. Fields marked (New) are to build. A screen never computes a model value itself: it shows what the backend sends.

| Screen | Request | Fields the screen needs | Meaning |
|---|---|---|---|
| Header status | `GET /health` | `status`, `version`; New: status of the ML service, the decisions service and the database, models present | Online, Offline or Checking; "Models trained: n of 4" |
| Season calendar | `GET /season/{team}/games` | season, game id, date, home, opponent id, team score, opponent score | The real games. The frontend hides results after the replay point. |
| Roster tab | `GET /season/{team}/roster?before=` | player, position, games, starts, minutes, points, rebounds, assists per game, last game date; chance to play next game (New, P1) | Real averages before the replay date |
| Errors tab | `GET /season/{team}/prediction-errors` | per game: win chance, won, correct, log loss, Brier, stat error sums, availability hits and totals; techniques | Running error before the replay point. Pooled on the screen. |
| Wins tab | `GET /season/{team}/games/{game}/expected-wins` | wins so far, games played and left, mean, simulated mean, spread, 90% interval, distribution, games with win chance, simulations; New: `sigma`, `coverage_note` | Final wins of the season from this game. The response also carries `actual_final_wins`; the screen must never show it (the frontend type leaves it out on purpose). |
| Predict, win chance | `GET /season/{team}/win-chance/{game}` | `win_probability`, `home`, `technique`; `cutoff` (New) | Chance for the chosen team, and the report time it used |
| Predict, players | `GET /season/{team}/games/{game}/players` (both teams) | per player: id, name, position, age, last-10 minutes and stats, fatigue, days since last game, form, `availability`, `prediction` (points, rebounds, assists, `source` model or average), `spread`; New: `minutes_prediction {value, low, high}`, ranges per stat, `status`, `cutoff`, `value_per_minute` | The rows of the players table. A player with no prediction shows "No earlier game". |
| Predict, drivers (P2) | `GET /season/{team}/games/{game}/win-drivers` | feature label, direction, contribution in log-odds | The 5 largest pushes on the win chance |
| Decide, plan | `POST /season/{team}/games/{game}/plan` with `locks`, New: `profile`, `settings`, `seeds` | See the [plan output table](#52-game-plan-with-the-ga-dec-2-p0) | The GA plan |
| Decide, substitutions | `POST /season/{team}/games/{game}/substitutions` with `locks`, New: `profile` | `lock_error`, `error`, `block_minutes`, `blocks`, `contexts`, `paths` (lineups per context), `expected_value`, `states`, `seconds`; New: `dropped_players` | The MDP grid |
| Priorities drawer | `GET /priorities/profiles`, `POST /priorities/ahp` (New) | profile name, weights per criterion, CR, consistent | AHP weights and the consistency check |
| Review | `GET .../box-score` plus the players and win chance of that game | per player: played, minutes, points, rebounds, assists; New: plan check value and coach value | Prediction against the real game |
| Strategy | `POST /strategy/{team}/simulate`, `GET /league/{season}/standings?asof=`, `POST /trades/evaluate`, `GET /season/{team}/trades` (New) | per strategy: place chances, expected value; standings rows; plan before and after; trades with date, player, from and to team | Season-level decisions |
| Models | `GET /training/models`, `GET /training/models/{name}`; New: `.../evidence` | technique, target, features, split rows and seasons, validation and test metrics; New: baselines, tuning table, calibration bins, ROC and precision-recall points, residual summary, leakage results, ablation, comparison rows, forward result | Evidence per model |
| Data | `GET /data/catalogue`, `GET /data/{raw,processed,features}/...` | files, columns with type and missing share, rows by page; New: injury audit counts | Tables behind the models |
| Parameters drawer | `GET /parameters` (New) | name, default, unit, source, allowed range | Every hand-set number of [section 5.8](#58-decision-parameters) |

## 7. Frontend sketch

This section shows every screen as a wireframe, then lists what the user can change, what each control does and how the user moves between screens. Wireframes are boxes, not final art. Numbers in wireframes are placeholders unless the text cites a source. `[ ]` is a button, `( )` a choice, `[v]` a dropdown, `###` a chart, `...` a scrolling list.

### 7.0 Screen cards

The screen card is split in 3 tables so no fact repeats: who and why, the states, and the checks. Inputs and outputs of each screen are in the [data contract](#64-data-contract-per-screen). The controls a user can change are in the section of each screen.

**Who and why**

| Screen | Purpose and user | Status | Priority | Depends on | Section |
|---|---|---|---|---|---|
| Header and Home | Everyone: pick the team and replay point, see health, reach a level | Change (replay control, Params button and Strategy card are new) | P0 | `GET /health` | [7.3](#73-shell-and-home) |
| Season: Calendar, Roster | Coach: see the season so far and open the next game | Exists. New: Restart confirm, trade marker, Roster plays column | P0, Roster column P1 | Season games, roster, M4 | [7.4](#74-season-page-season) |
| Season: Errors | Examiner: running honesty of the predictions | Exists, stored result new | P0 | M1, M3, M4 | [7.4](#74-season-page-season) |
| Season: Wins | General manager: expected final wins | Change (strength shift) | P1 | M1, S1 | [7.4](#74-season-page-season) |
| Game: Predict | Coach: what will happen | Change (status, minutes, ranges) | P0, ranges P1, drivers P2 | M1, M2, M3, M4 | [7.5](#75-game-page-seasongameid) |
| Game: Decide | Coach: who starts, minutes, order | Change (profiles, seeds, rule plans, contexts) | P0, contingencies P1, replan P2 | Predict, AHP, GA, MDP | [7.5](#75-game-page-seasongameid) |
| Priorities drawer | Coach: set what matters | New | P0 | AHP routes | [7.5.1](#751-priorities-drawer) |
| Review | Coach and examiner: prediction and plan against the real game | Change (plan check) | P0 | Box score, M1 to M4, GA | [7.6](#76-review-seasonreviewid) |
| Strategy | General manager: tank or compete, trades | New | P1 | S1, GA, standings | [7.7](#77-strategy-page-strategy-fe-2-p1) |
| Models | Examiner: is each model honest? | Change (evidence tabs) | P0 | Evidence files per model | [7.8](#78-models-page-models) |
| Data | Examiner: what data feeds the models | Change (injury audit tab) | P0 for the audit | Injury ingestion | [7.9](#79-data-page-data) |
| Parameters drawer | Everyone: see every hand-set number | New | P1 | `GET /parameters` | [7.10](#710-parameters-drawer) |

**States** (the shared look of each state is in [section 7.11](#711-states-and-slow-calls-fe-4))

| Screen | Loading | Empty | Error | Not enough history | Missing model |
|---|---|---|---|---|---|
| Calendar | Skeleton grid | Replay point 0: "No played games yet. Move the replay point forward." | Alert with Retry | None | None |
| Roster | Skeleton rows | "No player has played for this team before the replay date." | Alert with Retry | Players with no game this season are not listed | Plays column shows "-" |
| Errors | Slow: expected time (progress bar P2) | "Play at least 1 game to see the errors." | Alert with Retry | Each metric shows the count it uses | Tile says "Not trained" for that model |
| Wins | Slow: expected time | After the last game: "The season is over." | Alert with Retry | At game 0 the win chances have no this-season history; the note says so | "Train the game result model first" |
| Predict | Skeleton cards | No next game: "The season is over." | Red banner with Retry | Fewer than 5 earlier games: "average" badge; no earlier game: "No earlier game" | Win chance "Not trained"; players use the last-10 average with the "average" badge |
| Decide | Stale: last plan stays with "Updating the plan..." | Fewer than 8 players can play: "Only N players are available. The rotation needs at least 8." (as built) | "No plan" with the reason; "No MDP plan" with the reason | Players with no earlier game are left out and listed below the table | With M4 missing every player counts as 100% likely to play, and the card says so |
| Review | Skeleton | Future game: not reachable (redirect to the calendar) | Alert with Retry | Players with no prediction show "-" for errors | Columns of a missing model show "-" |
| Strategy | Slow: expected time (progress bar P2) | Before the first run: the sentence of [section 7.15](#715-edge-cases-and-gaps-to-build) | Alert with Retry | Replay point 0 works; the note says the chances have no this-season history | "Train the game result model first" |
| Models | Skeleton tabs | None | Alert with Retry | None | "Not trained" card with Train now |
| Data | Note on slow tables | "No rows" | Alert with Retry | None | None |

**Checks** (acceptance criteria a tester can run in the app)

| Screen | Done when |
|---|---|
| Header and Home | Changing the team updates Season and Strategy. The replay point survives a reload. Stopping the ML service shows it as Offline in the header status within 1 check. |
| Calendar | No result after the replay point is visible anywhere on the page. Play next game moves the point by 1. Restart asks to confirm at 10 or more games. |
| Errors | The tile counts equal the number of games before the replay point. The second open is instant (stored result). |
| Wins | The real final total is never shown. The note names the seed and the shift. |
| Predict | Every player of both teams has a row. Every model number has a range (P1) or a badge. The cutoff time of the injury report is visible. |
| Decide | Any lock change gives a new plan or a reason within 5 seconds (proposed, as B-20). Minutes sum to 240 when "Meets all limits" shows. Profile change moves the plan only through the weights. |
| Priorities drawer | Apply is disabled when CR is 0.1 or more. The 4 ready profiles give the weights of [section 5.1](#51-player-value-with-ahp-dec-1-p0-dec-6-p1). |
| Review | Plan check shows both values and the label of [section 5.7](#57-evidence-for-the-decisions-dec-5-p0). |
| Strategy | For each strategy the chances of every final place (seeds 1 to 15 of the conference) sum to 100%. Every number says "estimate". |
| Models | Every model shows at least 2 baselines on the same rows, the split seasons and the "inspected" label on 2025-26. |
| Data | The injury audit counts match the ingestion log. |
| Parameters drawer | Every row of [section 5.8](#58-decision-parameters) is listed with default, unit and source. The fatigue and substitution cost sliders change the next MDP result. Reset all is P2. |

### 7.1 Design rules

| Rule | Value |
|---|---|
| Library | Mantine first. Custom CSS only in a CSS module next to the component. No `style={{}}` in JSX. |
| Colours | Dark scheme from the team blog, set only in `theme/theme.ts`: page `#061713`, card `#0f1e1b` with a thin mint border, accent mint `#2ef2b3`, text white, dimmed text `#8fb3a9`. |
| Feel | Calm layout, whitespace, large radius, system font stack |
| Window | Fluid width. On a wide screen each page fits the window with no page scroll. Long content scrolls inside a card (`PanelCard`). |
| Header | Sticky, translucent, blurred. No navigation links and no mobile menu. |
| Logic | Components draw. Hooks hold the logic. Every HTTP call goes through `src/api/`. |
| Labels | Every model estimate that is not real data says "estimate". Every slow call says how long it takes the first time. |
| Meaning of colour | Mint = good or win. Red = bad or loss. Amber = warning (doubtful, breaks a limit). Colour is never the only signal: pair it with text or an icon. |

### 7.2 Navigation map

Users reach pages from the Home cards. The header has the breadcrumbs, the team selector, the replay control, the Parameters button and the backend status. `AGENTS.md` must be updated to match.

```mermaid
flowchart TB
  H["Home /"] --> S["Season /season"]
  H --> ST["Strategy /strategy"]
  H --> M["Models /models"]
  H --> D["Data /data"]
  S -->|"click next game, or Plan this game"| G["Game page /season?game=ID<br/>1 Predict, 2 Decide"]
  S -->|"click a played game, Review"| R["Review /season?review=ID"]
  G -->|Back to calendar| S
  R -->|Back to calendar| S
  G -->|Coach priorities| P(["Priorities drawer"])
  G -->|Parameters| PA(["Parameters drawer"])
  ST -->|Open the next game plan| G
  M -->|Open a table in Data| D
  S --> ST
```

URL rules: pages use paths. Game and review are query strings on `/season` so the Season page stays mounted and keeps the replay point. Unknown paths show a friendly Not Found page. A game id that is not the next game shows a message, not a silent calendar.

### 7.3 Shell and Home

**Header (every page)**

```
+-----------------------------------------------------------------------------------------------+
| Playgorithm > Season > vs DET        [Your team: Boston Celtics v] [Replay: 24 of 82] [Params] [* Online] |
+-----------------------------------------------------------------------------------------------+
```

| Control | Does | Saved |
|---|---|---|
| Your team | Picks one of 30 teams. The Season and Strategy pages follow it. | Browser, default Boston Celtics |
| Replay | Shows the replay point as "24 of 82". Click to set a date or game number. | Browser, per team |
| Params | Opens the Parameters drawer ([section 7.10](#710-parameters-drawer)) | Browser |
| Status | Online, Offline or Checking. Click to show the 4 services and the model status. | None |

**Home `/`**

```
+-----------------------------------------------------------------------------------------------+
|   Playgorithm                                                                                 |
|   Predict the game. Decide the plan.                                                          |
|                                                                                               |
|  +---------------------------+  +---------------------------+  +---------------------------+  |
|  | 1  SEASON                 |  | 2  GAME PLAN              |  | 3  SUBSTITUTIONS          |  |
|  |  Tank or compete?         |  |  Who starts? How long?    |  |  When does each player    |  |
|  |  Is this trade worth it?  |  |  Before the game          |  |  enter and leave?         |  |
|  |  Strategic: months        |  |  Operational: days        |  |  Operational: in the game |  |
|  |  [Open Strategy  >]       |  |  [Plan the next game  >]  |  |  [Plan the next game  >]  |  |
|  +---------------------------+  +---------------------------+  +---------------------------+  |
|                                                                                               |
|  +---------------------------+  +---------------------------+  +---------------------------+  |
|  | Replay a season           |  | Trust the numbers         |  | Explore the data          |  |
|  | Boston: record 17-7       |  | 4 models, forward score   |  | 3 sources, 8,283 games    |  |
|  | [Open Season  >]          |  | [Open Models  >]          |  | [Open Data  >]            |  |
|  +---------------------------+  +---------------------------+  +---------------------------+  |
|                                                                                               |
|  Health: [ok] Backend  [ok] ML  [ok] Decisions  [ok] Database    Models trained: 3 of 4         |
+-----------------------------------------------------------------------------------------------+
```

The top row maps the 3 decision levels. The bottom row maps the support pages. If a model is missing, the Health strip turns amber and links to the Models page.

### 7.4 Season page `/season`

This is the main screen. The left card holds 4 tabs. The right column shows the next game and the selected game.

**Calendar tab (default)**

```
+---------------------------------------------------------+ +-------------------------------------+
| Season 2025-26 - Boston Celtics          [<]  Dec 2025 [>] | | NEXT GAME                           |
| Mon   Tue   Wed   Thu   Fri   Sat   Sun                  | | vs Detroit        [Home]            |
| +-----+-----+-----+-----+-----+-----+-----+              | | Wed 24 Dec 2025                     |
| |  1  |  2  |  3  |  4  |  5  |  6  |  7  |              | | Record 17-7      Games left 58      |
| |     | @MIA|     | vs  |     | @ORL|     |              | |                                     |
| |     | W   |     | CHI |     | L   |     |              | | [ Plan this game ]                  |
| |     |112- |     | W   |     |99-  |     |              | | [ Play next game ]                  |
| |     | 104 |     |121- |     | 104 |     |              | | [ Restart ]                         |
| |     |     |     | 98  |     |     |     |              | +-------------------------------------+
| +-----+-----+-----+-----+-----+-----+-----+              | +-------------------------------------+
| ...                                                       | | SELECTED GAME                       |
| Legend: mint win | red loss | outline next | grey future   | | @ Orlando        [Away]             |
|    [Trade deadline marker: 5 Feb]                         | | Sat 6 Dec  Boston 99 - 104 ORL      |
+---------------------------------------------------------+ | [ Review ]                          |
| ( Calendar )( Roster )( Errors )( Wins )                  | +-------------------------------------+
+---------------------------------------------------------+
```

| Control | Does |
|---|---|
| Month arrows | Move between months of the season |
| Click a played game | Select it. The right card shows the real score and a Review button. |
| Click a future game | Select it. The card offers "Jump to this game". |
| Click the next game | Open its game page |
| Plan this game | Open the game page |
| Play next game | Move the replay point by 1 game. Instant. |
| Restart | Set the replay point to 0. New: asks to confirm when 10 or more games are played. |
| Trade deadline marker (DEC-9) | Shows the deadline and the real trades of the team. Click for the list. |

**Roster tab**

```
| Player            Pos   GP   GS   MIN    PTS    REB    AST    Plays?  |
| Jayson Tatum      F     24   24   35.1   27.3   8.9    5.1    92%     |
| Jaylen Brown      G     22   22   33.4   25.0   5.4    3.6    74% [D] |
| ...                                                                    |
```

Players who played for the team before the replay point. Sort by any column. `[D]` is the Doubtful badge. "Plays?" is M4 for the next game (P1).

**Errors tab** (lazy: loads the first time it opens)

```
+---------------------------------------------------------------------------------------+
| Win accuracy   Log loss   Brier    Availability       Points MAE   Rebounds   Assists |
| 17 of 24       0.58       0.20     85% (always 80%)   4.7          2.1        1.3     |
|                                                                                        |
| Win accuracy over games    ###########       Points MAE over games    ###########     |
|                                                                                        |
| Last 5 games: Date   Home/Away   Win chance   Result        Points MAE                |
| ...                                                                                    |
|  Slow the first time (about 3.5 minutes)  [ spinner ]   (P2: progress bar, Cancel)  |
+---------------------------------------------------------------------------------------+
```

Pooled over games before the replay point. P0 shows a spinner with the expected time, and a stored result loads at once. P2 adds a backend job with a progress bar and Cancel.

**Wins tab**

```
+---------------------------------------------------------------------------------------+
| Expected wins 51.2   (90% range 46 to 56)       Record now 17-7    Expected final 51-31|
|                                                                                        |
|   #### simulated share (bars)    ---- exact distribution (line)    bright = 90% range  |
|   ###  ####  #######  ########  ########  ######  ####  ###                            |
|   44    46     48       50        52        54      56    58                            |
|                                                                                        |
| Next 5 games: date  opponent  win chance                                              |
| Note: 10,000 simulations, seed 42. Each run draws one strength shift (sigma from backtest)|
+---------------------------------------------------------------------------------------+
```

Never shows the real final total (by design, so the replay stays honest). After the season, the tab says the season is over. New in this spec: the note names the strength shift (S1).

### 7.5 Game page `/season?game=ID`

The game page has 2 steps. A stepper at the top lets the user jump between steps. Locks, the profile and the step live above the steps, so they survive a step change. They reset when the next game changes.

```
+---------------------------------------------------------------------------------------------+
| [< Back to calendar]   vs Detroit Pistons   Wed 24 Dec   [Home]                [Play the game]|
| ( 1 Predict )----------------( 2 Decide )                                                    |
+---------------------------------------------------------------------------------------------+
```

#### Step 1: Predict

```
+--------------------------------+ +------------------------------------------------------------+
| WIN CHANCE                     | | PLAYER PREDICTIONS            ( Players )( Matchup )       |
|   67%                          | | Player           Pos  Min       Pts        Reb     Ast  Plays|
|  [##############.......]       | | J. Tatum         F    35 (31-38) 27 (21-33) 9 (6-12) 5 (3-7) 92% |
|  Logistic regression, Set C   | | J. Brown         G    33 (29-37) 25 (19-31) 5 (3-8)  4 (2-6) 74% [Doubtful]|
|  Report cutoff: 00:00 ET       | | D. White   average G  28 -       14 -        3 -      4 -    81% |
|  Reads the injury report,      | | N. Queta   No earlier game                                |
|  not your plan. (M1)           | |                                                            |
|                                | | Ranges are 80% ranges.  [i] Why this number?              |
| WHY THIS NUMBER (P2)           | +------------------------------------------------------------+
|  + Rest days   up (+0.17)      |
|  - Out: Hauser down (-0.09)    |
|  + Last-10 margin up (+0.12)   |
+--------------------------------+
```

| Element | Meaning | Customizable |
|---|---|---|
| Win chance | M1 for the chosen team | No |
| Why this number (P2) | 5 largest contributions of the logistic model | Show 5 or 10 |
| Minutes, Pts, Reb, Ast | M2 and M3. Range is the 80% range. | Range on or off |
| Plays | M4 chance to play. Badge Doubtful under the threshold. | Threshold in the Parameters drawer |
| "average" badge | Player has fewer than 5 earlier games, so the last-10 average replaces the model | None |
| Matchup tab | Per position (G, G, F, F, C): our likely starter against theirs, with the value difference | Profile |

The page waits for both teams' players. A red banner shows an error with a **Retry** button.

#### Step 2: Decide

Three cards. A header strip holds the coach priorities and the plan settings.

```
+---------------------------------------------------------------------------------------------+
| Priorities: (o) Balanced ( ) Scoring ( ) Rebounding ( ) Playmaking ( ) Custom  [ Edit ]   |
| Diminishing returns: [----o------] 4%     Seeds: ( 1 )( 10 )     Doubtful under: 50%         |
+---------------------------------------------------------------------------------------------+
+-------------------------------+ +--------------------------------+ +---------------------------+
| 1 PLAYERS                     | | 2 GAME PLAN (GA)               | | 3 SUBSTITUTIONS (MDP)     |
| Player  Min Value  Plays Lock | | Value 143.2  Solve 410 ms      | | Context: (o)Bal ( )Play   |
| Tatum   35  1.31   92%  [Free]| | [Meets all limits]  10 seeds:  | |           ( )Reb          |
| Brown   33  1.22   74%  [Free]| |  mean 142.8 spread 0.6 feasible100%| |  Q1        Q2    Q3   Q4  |
| White   28  1.05   81%  [Starter]| Starting five                 | |  T . . . B ... ...        |
| Hauser  --  --     Out  [Out] | |  G Brown  G White  F Tatum     | |  B # # . #                |
| ...                           | |  F Pritchard  C Queta (C at F) | |  W # . # #                |
|                               | | Minutes: Tatum 36, Brown 36 ...| |  ...                      |
|  [ Clear all locks ]          | | Convergence ###########        | | Expected value 105.9      |
|                               | | Trade-off: [ Compare profiles ]| | MDP solve: 216 states 180ms|
|                               | | Compare: GA 143.2 | Top5 138.0 | | [ In-game replan ]        |
|                               | |  Equal 121.5 | Predicted 139.1 | |                           |
+-------------------------------+ +--------------------------------+ +---------------------------+
```

| Control | Does |
|---|---|
| Priorities (profile) | Picks the AHP profile. A change replans the GA and the MDP. |
| Edit | Opens the Priorities drawer ([section 7.5.1](#751-priorities-drawer)) |
| Diminishing returns | Slider from 0 to 10% (`rho`). 0 gives a straight-line value. |
| Seeds | 1 for a fast plan, 10 for the stability run |
| Doubtful under | Threshold of the Doubtful badge and of the start rule |
| Lock | Free, Starter or Out per player. A change replans after 250 ms. |
| Clear all locks | Sets every player to Free |
| Compare profiles | Opens the trade-off plot (3 runs, dominated plans greyed) |
| Compare with rule plans | Shows the value of the GA plan next to Top 5, Equal and Predicted minutes (DEC-5) |
| Context picker | Shows the lineups of the balanced, playmaking or rebounding path |
| In-game replan (P2) | Opens the replan panel (DEC-4). Hidden until built. |

Cards 2 and 3 show the last result while a new one loads ("Updating the plan..."). A lock that makes the plan impossible shows a red "No plan" alert with the reason. A state-cap error on the MDP shows "No MDP plan" with the message and the players dropped by the fallback.

**Substitutions grid in detail**

```
Blocks:        Q1             Q2             Q3             Q4
               1  2  3        4  5  6        7  8  9        10 11 12
Tatum          S  #  #        .  #  #        #  #  .        #  #  #
Brown          S  #  .        #  #  #        #  .  #        #  #  .
White          S  #  #        #  .  #        #  #  #        .  #  #
...
Legend:  # on court   . bench   S starter   bold cell = player enters   Min column on the right
```

The grid size must come from the backend response (`block_minutes`, `blocks`). Today `RotationTimeline.tsx` hard-codes 12 blocks. Fix it.

**In-game replan panel (DEC-4, P2)**

```
+---------------------------------------------------------------------------+
| IN-GAME REPLAN                                                            |
| Now at block: [ 7 v ]  (Q3, minute 24)                                    |
| Current lineup: Tatum  Brown  White  Pritchard  Queta   (from the grid)   |
| Change: [Player v] is ( ) Out for the game ( ) Limited to [ 2 ] blocks    |
| Context now: ( ) Balanced (o) Playmaking ( ) Rebounding                   |
|                                              [ Replan ]   [ Reset ]       |
| Result: changed cells are highlighted in the grid. Expected value 98.4.   |
+---------------------------------------------------------------------------+
```

##### 7.5.1 Priorities drawer

```
+--------------------------------------------------------------+
| COACH PRIORITIES                                    [ Close ] |
| Compare 2 criteria. Scale: 1 equal ... 9 extreme.              |
|                                                                |
| Points   vs  Rebounds   [ 3 v ]  Points matter more           |
| Points   vs  Assists    [ 2 v ]  Points matter more           |
| Assists  vs  Rebounds   [ 2 v ]  Assists matter more          |
|                                                                |
| Weights   Points 0.54  ########   Rebounds 0.16  ##           |
|           Assists 0.30  ####                                   |
| Consistency ratio 0.01   [ Consistent ]   (under 0.1 is fine) |
|                                                                |
| If CR is 0.1 or more: [ Inconsistent. Revise your comparisons ]|
| [ Reset to Balanced ]                          [ Apply ]       |
+--------------------------------------------------------------+
```

The weights update as the user moves the selects. Apply is disabled while CR is 0.1 or more. The P2 version adds Steals and Blocks (ML-9).

### 7.6 Review `/season?review=ID`

For a played game. It compares the prediction with the real box score.

```
+---------------------------------------------------------------------------------------------+
| [< Back to calendar]   Review: @ Orlando   Sat 6 Dec   [Away]                               |
+---------------------------------------------------------------------------------------------+
| Win chance before  | Result            | Margin predicted/actual | Mean absolute error | Availability |
| 41%  model wrong   | L 99-104          | -3.1 / -5              | Pts 4.9 Reb 2.0 | 88% (always 80%)|
+---------------------------------------------------------------------------------------------+
| Player      Pos  Min (plan/actual)  Plays pred/act   Points pred/act/err   Reb ...   Ast ... |
| J. Tatum    F    35 / 36            yes / yes        27 / 31 / +4          9 / 11 / +2 ...  |
| J. Brown    G    33 / DNP           74% / no         25 / - / -            ...              |
+---------------------------------------------------------------------------------------------+
| Plan check (P0, DEC-5): your GA plan scored with the real box score:  value 139  vs actual minutes 132 |
+---------------------------------------------------------------------------------------------+
```

New: the Plan check line uses the realised-value backtest of [section 5.7](#57-evidence-for-the-decisions-dec-5-p0). The Margin tile today comes from a browser rule (`planMargin` in `frontend/src/hooks/season/lineup.ts`: win chance and player plus-minus), not from a model. That breaks the data contract rule of section 6.4. Proposed: drop the Margin tile in P0, since no model predicts a margin. The table scrolls horizontally inside its card on narrow screens.

### 7.7 Strategy page `/strategy` (FE-2, P1)

Two tabs: Tank or compete, and Trades.

**Tank or compete**

```
+---------------------------------------------------------------------------------------------+
| STRATEGY at game 41 of 82            Estimate. Based on win chances and stated assumptions.   |
+--------------------------------+ +------------------------------------------------------------+
| YOUR GOAL                      | | RESULT                                                     |
| Playoff berth vs top-5 pick    | |            Compete          Tank                           |
| [ 3 v ] playoffs matter more   | | Playoffs   62%              9%                             |
| Tank strength:  small  medium  | | Play-in    21%             18%                             |
|   large  [ medium ]            | | Top-5 pick     4%          31%                             |
|                                | | Expected value  5.9         2.7                            |
| [ Run simulation ]             | | Recommended: COMPETE                                       |
|  10,000 seasons, seed 42       | | Range over tank strength: compete wins in 3 of 3 cases     |
+--------------------------------+ | ### bar chart of places for both strategies                |
                                   | Standings (30 teams, at replay date):  East | West         |
                                   +------------------------------------------------------------+
```

| Control | Does |
|---|---|
| Replay point | Taken from the header |
| Goal weights | One ratio from 1 to 9: how much more a playoff berth matters than a top-5 pick ([section 5.5](#55-tank-or-compete-dec-7-p1), step 4). Not AHP. |
| Tank strength | Small, medium or large drop in team production (the shift range, defined in [Q10](#93-settled-questions)) |
| Run simulation | Calls `POST /strategy/{team}/simulate`. Shows a spinner with the expected time (progress bar is P2). A stored result loads at once. |
| Standings | Real standings at the replay date (`GET /league/{season}/standings`) |

**Trades**

```
+---------------------------------------------------------------------------------------------+
| TRADE EVALUATOR                       Estimate. No salary check. No picks.                    |
| We send:  [Add player v]  Hauser  x                 We get:  [Team v][Add player v] Walker x  |
|                                                                                              |
| BEFORE                       AFTER                          CHANGE                           |
| Plan value 143.2             Plan value 146.8               +3.6                              |
| Starters: Brown White ...    Starters: Brown White Walker.. Hauser out, Walker in             |
| Expected wins 51.2  (M5)     Expected wins 52.0  (46-57)    +0.8   (P2 only)                  |
| Note: a team change can be a trade, a release or a signing.                                   |
| [ Run evaluation ]   [ Open the new plan in the game page ]                                   |
+---------------------------------------------------------------------------------------------+
```

### 7.8 Models page `/models`

The page proves the models are honest. Each model has a tab. A top row has the Overview tab.

**Overview tab**

```
+---------------------------------------------------------------------------------------------+
| ( Overview )( Game result )( Minutes )( Player stats )( Availability )( Roster-aware, P2 )     |
+---------------------------------------------------------------------------------------------+
| Model          Technique           Metric        Baseline      Model      Better by    Forward |
| Game result    Logistic regression Log loss      0.687 home    0.585      0.102        0.581  |
|                                                  0.608 Elo                0.023               |
| Minutes        Ridge               MAE minutes   x.x last-10   x.x        x%           x.x    |
| Player stats   Ridge               Points MAE    4.671 last-10 4.641      0.6%         x.x    |
| Availability   Logistic regression Log loss      always plays  x.xxx      x            x.xxx  |
| Note: 2025-26 was inspected 9 times. Forward scores use games after the frozen date.          |
+---------------------------------------------------------------------------------------------+
```

**One model tab (Game result as the example)**

```
+---------------------------------------------------------------------------------------------+
| Logistic regression - target: home win - trained on 5,829 games, tuned on 2024-25, tested 2025-26|
| ( Metrics )( Baselines )( Tuning )( Calibration )( Charts )( Features )( Leakage )( Forward ) |
+---------------------------------------------------------------------------------------------+
| BASELINES (same rows)                                                                       |
| Model            Log loss  Brier   Accuracy  AUC                                            |
| Home wins        0.687     0.247   0.554     0.500                                          |
| Elo              0.608     0.210   0.678     0.726                                          |
| This model       0.585     0.200   0.693     0.750                                          |
| Gap to Elo: -0.023  95% interval [computed in the app]   [i] How we compute this                  |
+---------------------------------------------------------------------------------------------+
```

| Tab | Shows | Customizable |
|---|---|---|
| Metrics | Validation and test metrics, row counts, season labels | Choose validation or test |
| Baselines | The table above with paired intervals | None |
| Tuning | The grid table and a curve of validation error against the penalty, 2 folds | Hover a point |
| Calibration | Reliability diagram with 10 bins, ECE, Brier decomposition | Bin count (5, 10, 20) |
| Charts | Confusion matrix at the threshold, ROC curve, precision-recall curve | Threshold slider |
| Features | Group list with the count, the ablation steps and the coefficients | Sort by coefficient |
| Leakage | Shuffled-target AUC and random-split against season-split score | None |
| Forward | The one-shot 2026-27 result (160 games) against baselines, with the interval and the frozen specification | None |

Regressor tabs replace Charts with Residuals (against predicted value and against date), and Calibration with Range coverage. A model with no trained file shows a clear "Not trained" card with a **Train now** button that calls `POST /training`. The page reads the HTTP status, not the message text.

### 7.9 Data page `/data`

```
+---------------------------------------------------------------------------------------------+
| ( Catalogue )( Raw )( Processed )( Features )( Injury audit, new )                            |
+---------------------------------------------------------------------------------------------+
| Catalogue: Sources 5 | Files 40 | Size 9 GB | Used in training 4                              |
| > kaggle_eoinamoore_historical_nba    ... file  size  columns  [Used in training] [ Open ]    |
| > sportsdataverse_injuries            ...                                                      |
+---------------------------------------------------------------------------------------------+
| Raw/Processed/Features:  ( games )( team_games )( player_games ) ...                           |
| Columns card (name, type, missing %)            | Rows card (50 per page, pagination)         |
+---------------------------------------------------------------------------------------------+
| Injury audit, per season: games with a report n of n | Player id match rate x%                 |
|   Rows after the cutoff, excluded: n at 00:00 ET, n at tip - 90 min | Unmatched players n        |
+---------------------------------------------------------------------------------------------+
```

"Open" always switches tab, or shows a message when the table has no raw view. The Injury audit tab proves the leakage rule. It shows counts for both cutoffs (M1 and M4), per season, as in the local availability experiments of 14 December.

### 7.10 Parameters drawer

Opens from the header on any page. **P1 is read-only** (FE-3): it lists every hand-set number of [section 5.8](#58-decision-parameters) with its default, unit and source. The only values the coach changes in P1 are on the Decide strip: profile, diminishing returns, seeds and Doubtful threshold (B-15), plus fatigue and substitution cost sliders (B-30). Those changes live in the browser and travel in each request. They never change the config file. The input boxes, **Reset** and `[Sensitivity]` below are P2.

```
+--------------------------------------------------------------+
| PARAMETERS                                  [ Reset all ] [x] |
| ( Plan )( Substitutions )( Season )( Predict )               |
| Plan                                                           |
|  Max minutes per player         [ 36 ]   default 36  Judgement|
|  Max minutes tired player       [ 28 ]   default 28  Judgement|
|  Rotation size                  [ 8 ] to [ 10 ]               |
|  Off-position fit               [ 0.8 ]  Assumption           |
|  Diminishing returns            [ 0.04 ] Assumption   [Sensitivity] |
|  GA population / generations    [  50 ] / [  40 ]             |
| Substitutions                                                  |
|  Fatigue per block played       [0.015 ] Assumption   [Sensitivity] |
|  Substitution cost              [ 0.15 ] Assumption   [Sensitivity] |
|  Context persistence            [ 0.6 ]                       |
+--------------------------------------------------------------+
```

`[Sensitivity]` opens a small chart of the result against the value. This answers "where does this number come from?" in the demo: it is an assumption, and here is what happens if we change it.

### 7.11 States and slow calls (FE-4)

Every screen has the same 5 states.

| State | What shows |
|---|---|
| Loading, fast | A skeleton of the card |
| Loading, slow | The expected time and a spinner (P0). A progress bar and Cancel (P2). |
| Empty | A sentence that says what to do ("No played games yet. Move the replay point forward.") |
| Error | A red alert with the reason and a **Retry** button. The page stays usable. |
| Stale | The last result stays on screen with "Updating..." |

Slow calls and how we hide the wait:

| Call | First time | Fix |
|---|---|---|
| Prediction errors | About 3.5 minutes | Store the result per team and replay point. Backend job with progress is P2. |
| Expected wins | About 2 minutes | Store per replay date. Show in the Wins tab at once. |
| Game players | About 1 to 2 minutes | Warm the cache when the next game is selected |
| Data tables (processed, features) | About 80 seconds | Page on the server. Show a note. |
| Strategy simulation | Not measured. Proposed estimate: about 2 minutes per strategy for our team, like the Wins view. 30 teams (P2) not measured. | Store per replay date. Show the previous result while updating. |

Before the demo, the demo owner runs **Warm up** (a backend script) for the demo team and replay point. The status popover shows "Demo cache ready".

### 7.12 Responsive and accessibility

- On a wide screen (1280 px and up) pages fit the window. Long lists scroll inside cards.
- On a narrow screen the grid becomes 1 column and the page scrolls.
- Every control has a label for screen readers. Every colour carries text or an icon.
- Calendar cells have an `aria-label` with the full team name, date and result.
- Charts have a text summary ("Win accuracy 71% over 24 games") and a table option.
- Keyboard: tab order follows the page, Enter opens a game, Escape closes a drawer.

### 7.13 Component list

Reuse first. New components are marked.

| Component | Used by | New |
|---|---|---|
| `PanelCard`, `Stat`, `PageLayout`, `PageGrid` | Every page | No |
| `BackendStatus`, `TeamSelect`, `Footer` | Shell | No |
| `ReplayControl` | Shell | Yes |
| `ParametersDrawer`, `SensitivityChart` (P2) | Shell, Decide | Yes |
| `PrioritiesDrawer` | Decide | Yes |
| `RangeValue` ("27 (21-33)") | Predict, Review | Yes |
| `PlanCard`, `SubstitutionGrid`, `ContextPicker`, `ReplanPanel` (P2) | Decide | Partly (grid exists) |
| `RulePlanCompare`, `ProfileTradeoffPlot` | Decide | Yes |
| `StrategyResult`, `StandingsTable`, `TradeBuilder` | Strategy | Yes |
| `ModelEvidenceTabs`, `ReliabilityChart`, `RocChart`, `ConfusionMatrix`, `ResidualPlot`, `TuningCurve`, `BaselineTable` | Models | Yes |
| `RetryAlert`, `JobProgress` (P2) | Every slow screen | Yes |

### 7.14 Demo path

The demo is 30 minutes, online, with no slides. The app tells the story. The table maps each minute to a screen.

| Minutes | Screen | Proof |
|---|---|---|
| 0 to 2 | Home | The 3 decision levels |
| 2 to 8 | Season, then Models (Overview, Baselines, Calibration, Leakage, Forward) | Real data, no leakage, linear models with evidence |
| 8 to 11 | Game page, Predict | Win chance, ranges, chance to play, injury status, drivers (if P2 is built) |
| 11 to 16 | Decide, GA card | Search under limits, convergence, stability |
| 16 to 20 | Priorities drawer, then Compare profiles | Multicriteria: switch to the rebounding coach and the starters change |
| 20 to 22 | Decide, rule plan compare, Review plan check | The GA adds value |
| 22 to 25 | Substitutions, context picker, in-game replan (only if P2 is built) | Sequential decisions |
| 25 to 28 | Strategy: tank or compete, then a trade | The strategic level |
| 28 to 30 | Parameters drawer, Models Overview note | Honest limits |

Open the Errors and Wins tabs before the demo, or run Warm up.

### 7.15 Edge cases and gaps to build

| Screen | Case | Behaviour |
|---|---|---|
| Predict, Decide | Injury status | A **Status** column next to Plays shows the official status ("Out, ankle", "Questionable"). It is the most visible new input. |
| Strategy, Trades | Player search | Searchable select of players by team at the replay date. The trade is rejected when our roster falls under 8 players with a prediction. A player with no game this season shows "No earlier game" and is left out. |
| Strategy | Before the first run | The Result card says "Run the simulation to compare compete and tank (a few minutes the first time)." |
| Substitutions replan (P2) | Lineup changed by the coach | The 5 names are editable selects, prefilled from the grid. |
| Review | Past game with no stored plan | A **Compute plan check** button with a slow state, not a run on load. |
| Models | M2 or M3 missing | Predict shows the last-10 minutes or average with an "average" badge. The Overview row says "Not trained". |
| Game page | Replay point changes while open | The page closes and the calendar shows "The next game changed. Locks were cleared." |
| All stored results | After a retrain | Clear stored strategy, wins and errors results. Show their timestamp ("computed 3 January, model of 2 January"). |
| Home | Models count | "Models trained: n of 4" for M1 to M4. M5 (P2) shows as "optional" when it exists. |
| Demo | Slow steps | Keep a recording for the Strategy and Errors steps. |

### 7.16 Edge cases across the game flow

**Fault found in the code (P0, item B-03).** Today the players of a game are the players with a box score row for our team in **that same game** (any minutes, 0 included). So the list itself comes from the game being predicted, which breaks [leakage rule 6](#leakage-rules): a player who was not with the team that night never shows, and a new signing shows before his first game. The fix: the players of a game are the [M4 population](#m4-availability-chance-to-play-change-p0) (last game for this team within 30 days, plus the team's injury report before 00:00 US Eastern of game day). A rookie or new signing who is in neither list does not show until his first game. The box score of the game is read only by the Review.

| Case | What the user sees | Rule behind it | Status |
|---|---|---|---|
| Player listed Out on the injury report | Status "Out, reason" in Predict. Chance to play near 0. Decide pre-sets the lock to Out; the coach can undo it. | M4 status features; lock default from status | New |
| Player Doubtful or Questionable | Doubtful badge under the threshold. Contingency line "If X sits: ..." | DEC-10 | New |
| Player injured with no report (box score only) | Chance to play falls with the missed streak. No status. | M4 history features | Exists |
| Rookie, first game of his career | Listed with "No earlier game". No prediction. Left out of Decide and named below the Players card. | [Leakage rule 5](#leakage-rules) | Exists |
| Player with 1 to 4 games this season | Mean of his last 10 played games (any season) with the "average" badge. Included in Decide. | Leakage rule 5 | Exists |
| Player traded mid-season | His history follows him: earlier games for his old team count. He joins the new team's list from the injury report or after his first game there (after B-03). Calendar shows the trade marker (DEC-9). | History by player, not by team | Exists for history, New for the list and the marker |
| Veteran back from a long absence | Previous-season features (shrunk) carry him until 5 games. Days since return is a feature in M2. | M2 and M3 features | New |
| Fewer than 8 players can play | Decide shows "Only N players are available. The rotation needs at least 8." No plan, no grid. Predict still works. | `lock_error`, as built | Exists |
| Fewer than 5 players allowed to start (many under the threshold) | "No starting five fits" with the count. Coach can lock a doubtful player as Starter. | Start rule | Exists |
| Overtime | The plan covers 48 minutes only. Review shows real minutes, which can exceed the plan; the Review notes "overtime" (from `TeamStatistics`: `otAllPoints` above 0, proposed). | Plans are regulation only ([Q4](#93-settled-questions)) | New note |
| Back-to-back | Predict shows a "B2B" tag on the team. Players are "tired": cap 28 minutes. | Tired rule ([section 5.2](#52-game-plan-with-the-ga-dec-2-p0)) | Exists, tag New |
| First game of the season | Season windows are empty. Today's M1 fills them with training means. Set C uses the shrunk previous-season margin and missing flags. Every player has fewer than 5 games this season, so all show the "average" badge: the mean of their last 10 played games, which come from the previous season (as built). Only true rookies show "No earlier game". See [Q5](#93-settled-questions). | Leakage rules 1 and 5 | Exists, Q5 open |
| Last game of the season | Wins view shows the final total as the only outcome. Strategy says "Season over". | S1 | Exists |
| Two games on the same day in the data | All games of a day see the same history. | Leakage rule 1 | Exists |
| Game with no injury report for one team | "No report" note next to the cutoff. Model uses the "no report" flag. | M1, M4 | New |
| Player with no position flag | Position from his most common starting position, then forward | [Known data limits](#known-data-limits-say-them-in-the-paper) | Exists |

## 8. Delivery plan

Today is 14 December. We have 19 days to the feature freeze and 28 days to the demo.

### 8.1 Dates

| Date | Milestone |
|---|---|
| 18 December | First paper draft (state of the art). Specs of every package. |
| 24 December | **Go or no-go.** Each owner shows the main feature working. Cut what is not close. |
| 2 January | **Feature freeze.** Only fixes after this day. |
| 3 to 10 January | Store slow results, rehearse, write the paper |
| 10 January | Final paper |
| 11 January | Technical demo (online, 30 minutes) |
| 14 January | Pitch (in person, 5 minutes) |
| 15 January | Final blog update |

### 8.2 Packages and order of work

The 5 packages extend the 7 December meeting prep. The prep gave WP1 tuning, leakage, baselines and charts, and put injury reports in WP5. This spec adds the M1 injury port and a few new routes, so **we accept the extra ML scope**. Task order inside the packages follows the dependencies.

```mermaid
flowchart LR
  I["Injury ingestion + audit<br/>Allen, by 19 Dec"] --> M1["M1 port (ML-1)<br/>WP1, by 24 Dec"]
  I --> M4["M4 upgrade (ML-3)<br/>WP5, by 24 Dec"]
  M1 --> EV["Evidence package (ML-2)<br/>WP1, by 24 Dec"]
  M1 --> S1["Season simulation, our team (ML-8)<br/>WP4 Pedro, by 2 Jan"]
  AHP["AHP + profiles (DEC-1)<br/>WP2, by 24 Dec"] --> GA["GA changes (DEC-2)<br/>WP2 and WP3"]
  GA --> RP["Rule plans + backtest (DEC-5)<br/>WP3, by 24 Dec"]
  GA --> MDP["MDP contexts (DEC-3)<br/>WP3, by 24 Dec"]
  MDP -.-> RE["Live replan (DEC-4, P2)<br/>WP3"]
  S1 --> TC["Tank or compete (DEC-7)<br/>WP4, by 2 Jan"]
  GA --> TR["Trade evaluator (DEC-8)<br/>WP5, by 2 Jan"]
```

| Package | Owner | P0 and P1 tasks | Ranked cut order if time runs out |
|---|---|---|---|
| WP1 Model evidence | Domingos | ML-1 port, ML-2 evidence package (baselines, tuning script, leakage tests, calibration diagram), ML-4 minutes model, ML-5 richer player features, ML-5a ranges | Drop ML-5, then calibration. Keep baselines, tuning and leakage tests. |
| WP2 Coach priorities | Simao | DEC-1 AHP and profiles, diminishing returns, DEC-6 profile plot, priorities drawer | Drop the plot. Keep the weights. |
| WP3 Plan proof | Edu | DEC-13 GA repair (first task), DEC-5 rule plans and realised-value backtest, DEC-3 contexts and context picker, DEC-10 contingency plans | Drop DEC-10, then the backtest. Keep the repair and the rule plans. |
| WP4 Season strategy | Pedro | ML-8 simulation of our team with a strength shift, DEC-7 tank or compete (2 strategies, 1 replay date), DEC-9 deadline marker | Drop the marker. |
| WP5 Trades and injuries | Allen | Injury ingestion and audit, players list from before the game (B-03), ML-3 availability upgrade, DEC-8 trade evaluator by plan value | Drop DEC-8. Keep the ingestion and ML-3. |
| Shared | Pedro (demo owner) | Fix the 2021-22 bug, service hygiene (B-04), FE-3 read-only parameters and 3 sliders, FE-4 retry, expected time and warm-up script, paper draft of 18 December (Pedro) | Drop the sliders. |

**Why this cut.** P0 plus P1 as first drafted needed about 210 hours or more, and the team has about 5 people x 19 days x 2 hours. The cut order below was applied. The experiments of 14 December added work: the GA repair (P0), ML-4, ML-5 and DEC-10 (P1). They put ML-1b, DEC-12 and DEC-16 in P2. Do the items in this order only when the earlier ones are done.

| Moved to P2 or P3 | What stays |
|---|---|
| Per-minute rate models (rejected by test) and ML-1b, DEC-12, DEC-16 | M2 minutes, M3 totals with more features, residual-quantile ranges (ML-5a) |
| 30-team league simulation | Our team only, with the strength shift and a fixed lottery table by final-win rank |
| Live replan (DEC-4) | The context picker already shows sequential decisions |
| Editing every parameter, sensitivity charts, `PUT /parameters` | Read-only list and 3 sliders |
| Job queue with progress and Cancel | Stored results and a spinner with the expected time |
| `POST /tune` and `GET /models/{name}/evaluation` in the ML service | A backend script writes one JSON per model. The backend serves it. |
| Trade wins version (needs M5) | Plan value only |
| Rolling forward panel | One-shot result of 160 games |

**Dependency risk.** WP1 waits for the injury ingestion (19 December). If it slips, ML-1 and ML-3 slip together. WP1 starts with a task list that needs no injury data (14 to 19 December): baselines, tuning script, leakage tests on Set A.

### 8.3 Order of ML tasks

The order is in the [build checklist](#85-build-checklist). This table gives only the reasons.

| Order | Items | Why this order |
|---|---|---|
| 1 | B-02 GA repair, B-01 2021-22 fix | The repair changes every plan the app shows (about 2 days with the 40-problem test). The data fix is about 1 hour and moves every app number, so do it before any new measurement. |
| 2 | B-05 injury ingestion | M1 Set C, M4 and part of B-03 wait for it |
| 3 | B-06, B-07, B-08 Set C and M1 | The biggest measured gain on the win model. Set B (46 features) is the fallback. |
| 4 | B-09 to B-11 evidence and forward panel | The evidence is graded more than the number of models. Baselines and tuning can start on Set A while B-05 runs. |
| 5 | B-12 M4 | The largest measured gain in the project (log loss 0.434 to 0.228 on the new population) |
| 6 | B-21 to B-23 M2, M3, ranges (P1) | Ship M2 first: minutes are the largest error in the plan inputs |

### 8.4 Rules for every package

1. Write a 1-page spec before code. Pedro or Allen checks the basketball rules in it.
2. Keep the prediction calls in `ml_client.py` stable from 13 December. Add new calls. Do not change existing ones.
3. Test the feature in the running app, with the demo team.
4. Show the course topic on the page or in a tooltip.
5. Label estimates.
6. Write the paper paragraph and a blog post when the feature merges.

### 8.5 Build checklist

The single ordered list of work. Take the first open item whose dependencies are done. Section 8.3 gives the reasons for the ML order; when they differ, this list wins. "Done when" lines with a number marked (proposed) are this spec's suggestion, not a measured result. Every item is also done only when the checks of `AGENTS.md` pass and it works in the running app.

**P0: by the go or no-go check (24 December)**

| ID | Work item | Feature | Package | Depends on | Done when |
|---|---|---|---|---|---|
| B-01 | Recover the blank team ids of 2021-22 and later seasons from the home flag | Bug | Shared | None | A test shows every season from 2019-20 to 2025-26 with 26,000 to 33,000 player rows. Checked on the raw files on 14 December: the home flag gives a team id for every blank row (31,297 of 31,321 in 2021-22, also 155 in 2024-25 and 130 in 2025-26) and agrees with every id that exists. Models retrained. The Models page shows the new row counts. |
| B-02 | GA repair step, best plan ever, generic in the decisions service | DEC-13 | WP3 | None | On 40 test problems from the local GA experiments of 14 December (exact values by dynamic programming), the mean gap to the exact value is under 1% and every plan meets the limits (proposed). Same seed gives the same plan. One plan solves in under 2 seconds on a laptop (proposed). |
| B-03 | Players of a game come from the roster before the game, not from its box score | Bug ([7.16](#716-edge-cases-across-the-game-flow)) | WP5 | 30-day rule: none. Injury part: B-05 | Deleting the box score rows of the predicted game leaves the players list unchanged (test). A team's first game of the season lists the players of [Q12](#93-settled-questions). |
| B-04 | Service hygiene: ML 400 becomes 422, the ML service keeps loaded models in memory, the request cache clears after training | ML risks ([4.11](#411-ml-risks)) | Shared | None | A bad feature row gives 422 with the reason. A second prediction call does not read the model file. A retrain changes the next answer. |
| B-05 | Injury report ingestion and audit | ML-1, ML-3 | WP5 | None | Report rows are loaded with their report time and matched ids. The audit counts show on the Data page. Leakage test (b) of [section 4.9](#49-evidence-package-ml-2-p0) passes. |
| B-06 | ML service options: median imputer with missing flags, row weights, one model per target | ML-1, ML-5 | WP1 | None | Each option has a test. Defaults leave today's models unchanged. |
| B-07 | Set C feature table (38 named columns) | ML-1 | WP1 | B-05 | The column names match the finetune list. Leakage tests (a) and (b) change zero values. |
| B-08 | Train M1 on Set C with the 2-fold tuning | ML-1 | WP1 | B-06, B-07 | Fold B and mean targets of [section 4.10](#410-targets-and-acceptance) are met, or Set B ships and the Models page says why. |
| B-09 | Evidence files per model (baselines, tuning table, calibration bins, charts, leakage results, ablation, learning curve, comparison rows) served by `GET /training/models/{name}/evidence` | ML-2 | WP1 | Baselines and tuning on Set A: none. Final: B-08 | Each trained model has an evidence file with at least 2 baselines on the same rows. |
| B-10 | Models page: Overview and evidence tabs, Not trained card | FE-1 | WP1 | B-09 | The [Models checks](#70-screen-cards) pass. |
| B-11 | Forward holdout panel (one-shot 160 games, frozen specification) | ML-2 | WP1 | B-08 | The panel shows the frozen settings and the interval, and says if the port differs from the frozen specification. |
| B-12 | M4 upgrade: population, team-game history, injury status at 90 minutes before tip | ML-3 | WP5 | B-03, B-05 | Targets of [section 4.10](#410-targets-and-acceptance). Predict shows status and cutoff. A player listed Out arrives locked Out in Decide, marked "from report", and the coach can undo it. |
| B-13 | AHP routes and the 4 ready profiles | DEC-1 | WP2 | None | `POST /priorities/ahp` returns the weights and CR of the [table in 5.1](#51-player-value-with-ahp-dec-1-p0-dec-6-p1) for each profile. CR of 0.1 or more is marked inconsistent. |
| B-14 | Plan and MDP read the profile; production weights leave `config.yaml`; diminishing returns `rho` | DEC-1, DEC-2 | WP2 | B-02, B-13 | One source of weights. `rho` = 0 gives today's straight-line values. |
| B-15 | Priorities drawer and the Decide strip (profile, `rho`, seeds, threshold) | DEC-1 | WP2 | B-14 | The [Priorities drawer checks](#70-screen-cards) pass. |
| B-16 | 10-seed stability run | DEC-2 | WP3 | B-02 | The GA card shows mean, spread and share feasible. |
| B-17 | Rule plans (Top 5, Equal, Predicted minutes) and the realised-value backtest on 20 games | DEC-5 | WP3 | B-14 | The Decide compare line and the Review plan check show values. A table of 20 games has the mean difference and its interval. |
| B-18 | MDP: context picker, AHP bonus, state cap fallback, grid size from the response | DEC-3 | WP3 | B-13 | All 3 paths show. A 10-player plan returns a grid or the dropped players. The grid has no hard-coded block count. |
| B-19 | MDP against fixed timeline and greedy order on 20 games | DEC-3 | WP3 | B-18 | A table with the mean gain and its interval, written in the paper, whatever the sign. |
| B-20 | Retry alerts, expected time on slow calls, stored results, warm-up script | FE-4 | Shared | None | After warm-up, the demo path of [section 7.14](#714-demo-path) has no wait over 5 seconds (proposed). |

**P1: by the feature freeze (2 January)**

| ID | Work item | Feature | Package | Depends on | Done when |
|---|---|---|---|---|---|
| B-21 | M2 minutes model | ML-4 | WP1 | B-01, B-05, B-06 | Target of [section 4.10](#410-targets-and-acceptance), or the plan keeps the last-10 minutes and the Models page says so. |
| B-22 | M3 richer features and 4 more stats | ML-5 | WP1 | B-21 | Target of section 4.10. RMSE reported for steals and blocks. The feature list of M2 includes "games with the new team" ([Q11](#93-settled-questions)). |
| B-23 | 80% ranges for M2 and M3 | ML-5a | WP1 | B-21, B-22 | Coverage 76% to 84% on test and on the forward holdout, as in section 4.10. Predict shows "27 (21-33)". |
| B-24 | Contingency plans for Questionable and Doubtful players | DEC-10 | WP3 | B-12, B-16 | One line per doubtful player with the plan change and value change. |
| B-25 | Season simulation of our team with the strength shift and its backtest | ML-8 | WP4 | B-08 | Coverage and CRPS on 2024-25 at 3 replay dates in a table. The Wins note names the shift. |
| B-26 | Tank or compete | DEC-7 | WP4 | B-25 | The [Strategy checks](#70-screen-cards) pass for the tank tab. |
| B-27 | Real trades and the deadline on the calendar | DEC-9 | WP4 | B-01 | The marker lists the real team changes of the chosen team. |
| B-28 | Trade evaluator by plan value | DEC-8 | WP5 | B-14 | Before and after plan values show. Removing and adding the same player gives the same value. |
| B-29 | Strategy page | FE-2 | WP4, WP5 | B-26, B-28 | The Home card opens the page. Both tabs run on the demo team and pass the [Strategy checks](#70-screen-cards). |
| B-30 | Parameters drawer (read-only list, 3 sliders) and `GET /parameters` | FE-3 | Shared | B-14 | The [Parameters checks](#70-screen-cards) pass. |
| B-31 | Profile trade-off plot | DEC-6 | WP2 | B-14 | 3 plans on 2 axes, dominated plans greyed. |
| B-32 | Fix the documents of [section 10.2](#102-documents-to-fix-once-the-team-agrees) and `AGENTS.md` | Docs | Shared | Team decisions of 9.1 | No document contradicts this spec on a listed item. |

**P2 and P3.** Build P2 items (ML-1b, ML-6, ML-7, ML-9, ML-10, DEC-4, DEC-11, DEC-12, DEC-14, DEC-15, DEC-16, the 30-team simulation, the job queue) only after the owner's P0 and P1 items are done. Never build P3 items. The [feature table](#feature-table) is the list.

### 8.6 Work per person

The same items as the [build checklist](#85-build-checklist), grouped by owner. Work from top to bottom.

| Person | P0 (by 24 December) | P1 (by 2 January) | Waits for |
|---|---|---|---|
| Pedro | B-01, B-04, B-20, paper draft of 18 December | B-25, B-26, B-27, B-29, B-30, B-32 | B-25 waits for B-08 (Domingos) |
| Domingos | B-06, B-07, B-08, B-09, B-10, B-11 | B-21, B-22, B-23 | B-07 waits for B-05 (Allen) |
| Simao | B-13, B-14, B-15 | B-31 | B-14 waits for B-02 (Edu) |
| Edu | B-02, B-16, B-17, B-18, B-19 | B-24 | B-17 waits for B-14, B-18 for B-13 (Simao). B-24 waits for B-12 (Allen) |
| Allen | B-05, B-03, B-12 | B-28, with Pedro on B-29 | B-28 waits for B-14 (Simao) |

**Longest chain: B-05, B-07, B-08, B-25, B-26, B-29.** A late injury ingestion delays all of it, so B-05 starts first (target 19 December). If it slips, ship Set B for B-08.

### 8.7 What gets graded

Both courses grade one joint challenge. Source: [course alignment](COURSE_ALIGNMENT.md), read from the course slides on 2 December.

| Challenge part | Weight | Date | What to hand in |
|---|---|---|---|
| Blog | 10% | Final update 15 January | One post for each merged feature |
| Report or paper | 30% | Draft 18 December, final 10 January | State of the art, work description, results |
| Demo | 50% | 11 January | The [demo path](#714-demo-path) |
| Pitch | 10% | 14 January | 5 minutes, 1 presenter |

The challenge is half of the grade; the individual exam is the other half. Each needs at least 7.5 out of 20. The PLNTDIA article rubric gives 15% to the state of the art and 20% to the work description of the PLNTDIA content.

| Course topic | Where we show it |
|---|---|
| Preprocessing, season split, leakage (AAUTIA) | [Leakage rules](#leakage-rules), evidence item 3 |
| Regression and classification with evaluation (AAUTIA) | [Model cards](#4-machine-learning-spec), [evidence package](#49-evidence-package-ml-2-p0) |
| Trees and ensembles (AAUTIA) | Comparison rows only (evidence item 8) |
| Search and metaheuristics | GA plan with repair (DEC-13, DEC-2) |
| Multicriteria | AHP priorities (DEC-1) |
| Sequential decisions | MDP substitution order (DEC-3). Cite Puterman, the slides do not cover MDPs |
| Simulation and decision under risk | Season simulation and tank or compete (S1, DEC-7) |
| Decision support system | Paper figure with 4 parts: data (PostgreSQL, feature tables), models (ML service, GA, MDP), knowledge (basketball rules in `backend/config.yaml`), interface (React app). The coach stays in the loop with the locks |
| Decision levels | Tank and trades are strategic. Game plan and substitutions are operational |

**Ask the professors** (before 18 December): Is the MDP accepted this year? Is one validation season plus 2 folds enough, or is more cross-validation needed? Does the NBA domain fit the team domain rule?

## 9. Open decisions and risks

### 9.1 Decisions taken

Taken on 14 December. The team can change any of them at a check-in.

| # | Topic | Decision |
|---|---|---|
| 1 | **Methods rule.** | Change `AGENTS.md` from "2 algorithms" to "linear models, GA, MDP and AHP weights". AHP only sets weights, it solves nothing. Tell Edu before B-13, because Edu removed AHP on 7 December. |
| 2 | **Finetune features.** | Port Set C only, as P0. It is the biggest gain we have. |
| 3 | **Test season rule.** | Treat 2025-26 as spent and use the forward holdout. |
| 4 | **Refit on train plus validation** | Yes, before the final test. Same as the finetune branch. |
| 5 | **Minutes model and richer player features.** | Build both as P1. Ship M2 first: it fixes the largest error ([appendix A](#appendix-a-feature-catalogue-tested-on-14-december)). |
| 6 | **Defence criteria (steals, blocks).** | P2. Not now. |
| 7 | **Demo team and date.** | Boston Celtics (the app default). Replay point: 6 February 2026 against Miami, the first game after the deadline. The story, checked in the data on 14 December: Nikola Vucevic plays his first Celtics game that day, Anfernee Simons played his last on 1 February, and Jayson Tatum plays his first game of the season on 6 March. It exercises the traded-player and returning-player cases. |
| 8 | **Base branch.** | Branch from `origin/development`: the app is already merged there (checked on 14 December). Then rebase the `feature/finetune-prediction` scripts onto it. |
| 9 | **12-page report.** | Follow the chapter targets of the 7 December prep. Add one line for each new model. |
| 10 | **Lottery odds and trade deadline.** | Keep the 2019 odds (14% for each of the 3 worst teams): the 2026 draft used them. The deadline was 5 February 2026. Both checked on 14 December ([odds](https://www.espn.com/nba/story/_/id/48560687/2026-nba-draft-lottery-date-odds-format-future-picks), [deadline](https://www.hoopsrumors.com/2025/08/2026-nba-trade-deadline-set-for-february-5.html)). From the 2027 draft a new "3-2-1" lottery with 16 teams applies ([NBA](https://pr.nba.com/nba-board-of-governors-approves-new-draft-lottery-system-to-address-tanking/)). We do not model it; say so in the paper. |
| 11 | **Injury report cutoff.** | 90 minutes before tip for the availability model, midnight for Set C as frozen. Show the time on screen. |
| 12 | **GA repair step.** | Yes, P0. The method stays a genetic algorithm. |

### 9.2 Project risks

| Risk | Chance | Effect | Response |
|---|---|---|---|
| Too many features for 19 days | High | Half-built features | P0 and P1 split, go or no-go on 24 December, cut order in section 8.2 |
| Injury ingestion slips past 19 December | Medium | M1 upgrade late | Ship Set B (46 features, tuned C) as the fallback. It is already measured. |
| The demo is slow or fails | Medium | Lose marks | Warm-up script, recording, rehearsal twice |
| The player stat gain is small | Medium | Hard questions | Show the 2.9% (points) and 5.9% (minutes) gains with baselines, and the combination of M2, M3 and M4. |
| Spec breaks a basketball rule | Medium | Weak answers | Pedro or Allen reads every spec |
| The MDP is questioned | Medium | Lost points on method choice | Prepare the justification (section 5.3), show the gain on 20 games |
| No salary data | Certain | Trades without salary match | Say it. Label every estimate. |
| Packages break each other | Medium | Lost time | Stable prediction calls, small pull requests, announce `config.yaml` changes |
| Holidays cut the working time | High | Less done by 2 January | Do the hard parts before 24 December |
| About 3.2 GB of data files are committed on `origin/development`, against the rule in `AGENTS.md` | Certain | Slow clones, files close to the 100 MB limit of GitHub | Do not add more. Removing them rewrites history, so the whole team must agree first. |
| One person knows the code (Edu made 37 of 50 commits on all branches, 14 December) | Medium | Bus factor | Edu walks the others through the code. Each person owns code in their package. |

### 9.3 Settled questions

Settled on 14 December. Pedro confirmed Q2, Q5 (plain average first), Q7 and Q1; the others were delegated. The team can change any of them.

| # | Question | Decision | Affects |
|---|---|---|---|
| Q1 | Is "Set A" the stored 45-column model, or the 48 columns that `backend/config.yaml` gives on the next retrain (3 strength columns)? | Report the stored 45-column model as Set A in the paper. Set C replaces both in the app, so do not spend time on 48. | M1, paper |
| Q2 | Should an Out status on the injury report pre-set the lock to Out? | Yes. The coach can undo it. The lock shows "from report". | Decide, B-12 |
| Q3 | Should Questionable players get the Doubtful badge? Our data says they play half the time. | No. Keep the badge at chance under 0.5. Show the status text beside it, and a contingency line (DEC-10). | Predict, Decide |
| Q4 | How do we treat overtime? | Plans cover 48 minutes. Minutes targets keep real minutes, overtime included. The Review marks overtime games. Test scaling to 48 minutes only if residuals show a problem. | M2, Review |
| Q5 | In the first games of a season, should a player with fewer than 5 games this season get a model prediction from his previous season? | P0: no, keep [leakage rule 5](#leakage-rules) and the "average" badge. P1: when M3 has the shrunk previous-season features, test the model from game 1 on the validation folds and switch only if it beats the average. | M2, M3, first games |
| Q6 | GA size: 50 x 40 with repair, or 30 x 20 when slow? | 50 x 40. Use 30 x 20 if one plan takes over 2 seconds on a team laptop. | B-02 |
| Q7 | Does the app follow the live 2026-27 season? | No for P0 and P1. The forward panel is one-shot. A data refresh step is P2. | Season page, B-11 |
| Q8 | Without the 30-team simulation, how do we turn our final wins into a place? | From the training seasons, take the mean win share of each conference seed (1 to 15) and of each league rank (1 to 30). Use win share, not wins, because 2019-20 and 2020-21 were short. Each simulated season gets the seed and the league rank whose mean is closest to its final win share. The seed gives playoff (1 to 6), play-in (7 to 10) and lottery (11 to 15) chances. The league rank gives the lottery odds from the table. Label it. | S1, tank or compete, Strategy checks |
| Q9 | Does the opponent also get a plan? | No. Predict shows the opponent players and their chance to play. Only our team is planned. | Predict, Decide |
| Q10 | Which tank shifts are "small, medium, large"? | Derive them from the drop in plan value when the 2, 3 and 4 best players are benched, converted with the M1 margin coefficient. Label it an assumption. | DEC-7 |
| Q11 | Should a traded player keep his history from his old team? | Yes (as built). His role may change, so M2 adds "games with the new team" as a feature (P1, proposed). | M2, M3 |
| Q12 | The 30-day rule lists nobody for the first team game of a season, and the experiments dropped those games. Who is listed then? | Players with a game for this team in the previous season, plus the midnight injury report. Offseason moves are not in our data, so this list can hold players who left; the coach locks them Out. Label these games in the Errors view. | M4, B-03, first games |

## 10. Appendices

### 10.1 Glossary

**Basketball words**

| Word | Meaning |
|---|---|
| Back-to-back (B2B) | Two games on two days in a row |
| Box score | The table of each player's stats after a game |
| Block (in the plan) | 4 minutes of game time. A game has 12 blocks, 3 per quarter. |
| Bench | Players not on the court. A player "on the bench" for the game gets 0 minutes. |
| DNP | Did not play: on the team that night, 0 minutes |
| G, F, C | Guard, forward, centre. The starting five has 2 G, 2 F and 1 C in this app. |
| General manager | The person who builds the roster: trades, signings, the draft |
| Injury report | The official list, published several times a day before a game, of players with a status |
| Lottery | The draw for the top picks of the draft among the 14 teams that miss the playoffs |
| Overtime | 5 extra minutes when the score is tied after 48 minutes |
| Play-in | Seeds 7 to 10 of each conference play for the last 2 playoff places |
| Regular season | The 82 games of each team before the play-in and playoffs |
| Rotation | The players who get minutes in a game (8 to 10 here) |
| Starting five | The 5 players on the court at tip-off |
| Status | Out, Doubtful, Questionable, Probable or Available on the injury report |
| Tanking | Losing on purpose to get a better draft pick |
| Tip-off | The start of the game |
| Trade deadline | The last day of the season when teams may trade players |

**ML and decision words**

| Word | Meaning |
|---|---|
| AAUTIA | The machine learning course |
| PLNTDIA | The planning and decision making course |
| Ablation | Remove or add one group of features and see how the score moves |
| AHP | Analytic hierarchy process: turns pair comparisons of criteria into weights |
| AUC | Area under the ROC curve: the chance that a random positive gets a higher score than a random negative. 0.5 is a coin flip. |
| Baseline | A simple rule the model must beat, such as "last-10 average" |
| Block bootstrap | Resample whole game days many times to get an interval for a difference |
| Brier score | The mean squared error of a probability. Lower is better. |
| Calibration | A model is calibrated when its 70% events happen about 70% of the time |
| CR | Consistency ratio of AHP. Under 0.1 is fine. |
| CRPS | Continuous ranked probability score: the error of a whole predicted distribution. Lower is better. |
| Cutoff | The latest time a piece of data may have to be used for a prediction |
| ECE | Expected calibration error: the gap between stated chance and real frequency |
| Elo | A team strength rating that goes up after a win and down after a loss |
| Feature | One input column of a model |
| Fold | One train and validation pair in tuning. We use fold A and fold B. |
| Forward holdout | Games after the frozen model date, scored once |
| GA | Genetic algorithm: keeps a population of plans, mixes the good ones, mutates them |
| Imputer | The rule that fills a missing value (mean, or median with a missing flag) |
| Inspected | A test score we looked at many times, so it is optimistic |
| Leakage | A feature that uses information not available at prediction time |
| Log loss | A score for probabilities. It punishes confident mistakes. Lower is better. |
| Logistic regression | A linear model that outputs a probability |
| MAE | Mean absolute error |
| MDP | Markov decision process: states, actions, rewards and a policy |
| Policy | The rule that picks an action in each state |
| Range (80%) | Low and high values that hold the real result in about 80% of games |
| Repair step | After each GA change, move the plan back inside the limits |
| Replay point | The number of games played in the replay |
| Ridge regression | A linear regression with a penalty that keeps coefficients small |
| Seed | The start number of a random generator. Same seed, same result. |
| Set A, B, C | The 3 feature sets of the win model ([section 4.3](#43-m1-game_result-the-win-chance)) |
| Value per minute | The weighted production of a player per minute, times his chance to play |

### 10.2 Documents to fix once the team agrees

The docs disagree in places. These are the ones that can mislead a reader. The 12 December review of the docs found 32. The top 10:

| Where | Problem | Truth |
|---|---|---|
| `AGENTS.md` | Says 2 algorithms | Decision 1 above |
| `docs/IMPLEMENTATION_PLAN.md` | Says availability uses a random forest and the player model uses linear regression | Config: logistic regression and ridge |
| `docs/IMPLEMENTATION_PLAN.md`, `COURSE_ALIGNMENT.md` | Still mention OR-Tools | None in the app |
| `docs/PROJECT_GUIDE.md` | Quotes 67.6% accuracy and 0.727 AUC from an old model (C = 0.01, 45 columns) as the current model | Current: accuracy 0.666, AUC 0.720 |
| `docs/` | Say game_result has 46 or 48 features | The stored model has 45 |
| `docs/IMPLEMENTATION_PLAN.md` | MDP cap 20,000 states | Config says 50,000 |
| `docs/SEASON_GAME_PAGE_IDEAS.md` | Describes an Evaluate step and a neural network | Removed |
| `backend/config.yaml` comment | Fatigue is minutes in the last 3 games | Code adds a 7-day window |
| `latex/seccoes/rotacoes.tex`, `horizonte.tex` | CP-SAT rotation and horizon | App uses the GA. Horizon is removed. |
| `docs/COMPLETE_FEATURES.md` | A 2-line stub | Replace with a link to this spec |

### 10.3 Branch inventory (14 December)

| Branch | Holds | Action |
|---|---|---|
| `feature/ml-reports-api` (local, remote deleted) | The app: 5 services, 3 models, the GA and MDP, the Season page | Nothing to merge: it is in `origin/development` |
| `origin/development` | The app and the LaTeX report in the new template. Also 80 data files under `data/`, about 3.2 GB | Base of the work |
| `origin/FEATURE/nba-data-prediction-and-planning` | LaTeX template rework, merged into `development` | Nothing |
| `origin/feature/finetune-prediction` | 10 new experiment scripts, 5 test files, 9 report folders (rounds 2 to 10), a forward test | Port Set C features (section 4.3) |
| `origin/main` | Initial commit | Nothing |

### 10.4 Facts to check before the paper

- Numbers tagged S in [appendix B](#appendix-b-state-of-the-art-and-how-we-use-it) come from search summaries only. Open the source before quoting them.
- The Walsh and Joshi ROI figures differ between versions and a corrigendum exists. Quote the direction, not the number.
- The LaTeX report states 5,829, 1,224 and 1,230 games per split. The app trains on 5,829 and validates on 1,226 rows. The difference is the same-day rule. Say which one you use.
- `reports/*` numbers come from the earlier scripts. Do not mix them with the app model numbers in one table without a column that says which pipeline made them.
- The finetune branch round 7 blend failed its own validation gate (0.597085 is worse than round 6, 0.596627), but its test numbers look best. Do not cite it as the winner.
- The finetune round 4 test column reuses round 3 probabilities.

### Appendix A: feature catalogue (tested on 14 December)

All features use earlier days only. Selection used the 2 validation folds. The 2025-26 season was scored once per experiment. These experiments ran locally; their code is not in the repository.

**Player models (M2 and M3).**

| Group | Features | Effect on points MAE / minutes MAE | Use |
|---|---|---|---|
| p1 history | Exponentially weighted means (half-life 3 and 10 games), season mean, previous season mean shrunk to the league mean (n / (n + 20)), trend, games played | -0.059 / -0.17 | Yes. The largest gain for stats. Essential for threes. |
| p3 minutes | Minutes over last 3, 5, 10, starter flag, fouls, last game, days since last game, team games missed, games since return, back-to-back | -0.034 / -0.93 | Yes. The largest gain for minutes. |
| p4 opponent | Opponent allowed per 36 minutes by position group, defensive rating, pace | small alone, -0.019 in the full set | Yes |
| p5 team and injuries | Team pace and rating, Elo difference, minutes, points, assists and usage of teammates listed Out, by position | -0.015 / -0.06, -0.012 / -0.05 in the full set | Yes |
| p2 advanced | Usage, shares, ratings, PIE, per-minute rates | about 0.001 after p1 and p3 | No |
| p6 body | Age, height, weight, draft number | about 0.001 | No |

**Did not help:** training from 2010 or 2015 for ridge, 2-stage minutes times rate, Poisson regression.

**Win model (M1).** See the table in section 4.3. **Did not help:** travel, altitude, game density, last-10 efficiency windows, a long or short training window.

**Warning.** Many variants were compared on the same 2 folds, so the validation gains are optimistic. Earlier seasons have no injury report (reports start in December 2018).

### Appendix B: state of the art and how we use it

We searched twice (12 and 14 December). Tags: **R** means we opened the page or abstract and saw the number. **S** means we saw it only in a search summary. Re-read any number on its source page before it goes into the paper. Sources from GitHub repositories and company sites are grey literature: we label them so and do not present them as research.

**Numbers to compare ourselves with** (samples differ, so rows are not like for like):

| Task | Benchmark | Source | Tag |
|---|---|---|---|
| Win chance, closing betting market | Log loss 0.597, Brier 0.206, accuracy 67.8% on 13,486 games (2012-13 to 2022-23) | Grey: [DuyThucCao](https://github.com/DuyThucCao/nba-win-probability-markets) | R |
| Win chance, stats only | Log loss about 0.60 to 0.63, Brier about 0.21 to 0.22, accuracy 64 to 68% | Same, plus [Syrreall](https://github.com/Syrreall/nba-model) | R |
| Win chance, peer reviewed | Logistic regression log loss 0.583, Brier 0.199, accuracy 68.8% (test 2024) | [Montrucchio et al. 2026, Information 17(1):56](https://www.mdpi.com/2078-2489/17/1/56). The same paper reports 87% accuracy for one variant: that looks like leakage. | R |
| Player stats, next game MAE | Points about 4.5, rebounds about 1.85, assists about 1.3, minutes about 4.6 to 4.7. Naive baselines: points about 4.7, minutes about 5.3. | Grey: [Syrreall](https://github.com/Syrreall/nba-model), [ibraheem-s234](https://github.com/ibraheem-s234/nba-player-prediction), [Dunks and Threes](https://dunksandthrees.com/about/epm) | R |
| Availability | Questionable players played about 48% of the time (fan site, 2026). Our own files give 50% (section 4.6). | Grey, and our data | R |

**What the literature says and what we do**

| Topic | Evidence | Our use |
|---|---|---|
| Calibration beats accuracy for decisions | Walsh and Joshi, [arXiv 2303.06021](https://arxiv.org/abs/2303.06021) (a corrigendum exists, quote the direction only). Kull et al. 2017 show [beta calibration](https://proceedings.mlr.press/v54/kull17a.html) can beat Platt scaling. | Select by log loss. Check reliability. |
| Better predictions do not always give better decisions | [Elmachtoub and Grigas](https://arxiv.org/abs/1710.08005) (predict-then-optimise), [Mandi et al., JAIR 2024](https://arxiv.org/abs/2307.13565), [Zhou and Guan 2026](https://arxiv.org/abs/2609.27245) | We score plans, not only predictions (section 5.7) |
| Shrinkage and time decay help player estimates | [Brown 2008](https://arxiv.org/abs/0803.3697) (baseball), DARKO and EPM public methods (grey) | Features of [appendix A](#appendix-a-feature-catalogue-tested-on-14-december) |
| Intervals with real coverage | [Conformal prediction tutorial](https://arxiv.org/abs/2107.07511), [conformalised quantile regression](https://arxiv.org/abs/1905.03222) | Stat ranges. Coverage is not guaranteed over time, so we report measured coverage. |
| Planning under prediction error | [Bertsimas and Sim 2004](https://doi.org/10.1287/opre.1030.0065), [Yu et al. 2026](https://arxiv.org/abs/2611.33820) | Robust plan option (section 5.2) |
| Basketball MDP and reinforcement learning | [Sandholtz and Bornn 2020](https://arxiv.org/abs/1812.05170) (shot clock MDP), [Chen et al. CIKM 2022](https://doi.org/10.1145/3511808.3557105), a [George Mason University thesis](https://digitalcollections.gmu.edu/items/edeb01d6-65f6-42f9-bd1f-ff49ad8100b3) on approximate dynamic programming for substitutions | We found no peer reviewed exact finite-horizon MDP for substitution order. We say "we did not find". |
| Fatigue and rest | Evidence is mixed. [Stephen et al. 2021](https://arxiv.org/abs/2112.14649) see small effects of cumulative fatigue. [Yu and Hu 2026](https://arxiv.org/abs/2603.26935) show game logs can reverse the sign of workload effects. | Fatigue is a sensitivity setting, not a causal fact |
| Genetic algorithms in basketball | [Perez-Toledano et al. 2019, PLOS ONE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0221258) build rosters with a multi-objective GA | We found no 2020 to 2026 journal paper on a GA for in-game rotation |
| AHP in player selection | Mostly fuzzy AHP with TOPSIS, older or weak venues | We found no strong NBA AHP paper. Cite Saaty and say so. |
| Player impact from play-by-play | Regularised adjusted plus-minus with a box-score prior (EPM, LEBRON, [Deshpande and Jensen 2016](https://arxiv.org/abs/1604.03186)) | Section 4.14 |

**Cited in our report already (in `latex/referencias.bib`):** Lampis et al. (2023), Horvat et al. (2023), Ouyang et al. (2024), Li et al. (2025), Grassetti et al. (2021), Kolias et al. (2022), Bhat et al., Guo et al. (2023), Sandholtz and Bornn (2020), Chen et al. (2022), Elo (1978). Two entries are unused (`kandhway2025`, `rodriguez2020`).
