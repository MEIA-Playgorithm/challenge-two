# Handoff for Allen: the prediction models of the report

Read [README.md](README.md) first. It lists the files that you own, the shared files and the contract with Pedro.

You can paste the section "Prompt for Claude Code" into a new Claude Code session at the repository root, on your branch `feature/report-models`.

## Where we are

The app has 2 trained models (`backend/config.yaml`, `training.models`):

| Model | Method | Target | Test result (2025-26) |
|---|---|---|---|
| `game_result` | Linear regression, 13 inputs | Home margin. The win chance comes from it. | Mean error 11.46 points. Winner right in 66.9% of 1,230 games. |
| `player_performance` | Ridge | Points, rebounds, assists, minutes | Points: 4.63 against 4.68 for the mean of the last 10 games |

The ML service (`ml/src/linear_model.py`) fits only linear regression and ridge. It stores nothing. The backend saves the versions in `model_versions`.

## What the report defines and the app lacks

The report is in `latex/seccoes/previsao_resultados.tex` and `latex/seccoes/desempenho.tex`. The scripts that did it first are `scripts/train_results.py` and `scripts/train_performance.py`. Copy their logic, not their structure.

| # | In the report | In the app today |
|---|---|---|
| 1 | Who wins: logistic regression (C in 0.1, 1, 10), random forest (300 trees, depth 10, leaf at least 15) and gradient boosting (depth 3, 200 iterations, L2 of 1 or 10). The best on validation log loss wins. | Only linear regression of the margin |
| 2 | Baselines: home win frequency and the Elo probability | The season margin only |
| 3 | Elo: R0 = 1500, K = 20, H = 65. Update after the whole day. Carry 75% of the distance from 1500 into the next season. `diff_elo` is an input. | None |
| 4 | 46 inputs: 39 differences (last 5, last 10 and season means of 13 measures) and 7 of schedule and Elo | 13 inputs |
| 5 | Metrics: log loss, accuracy at 0.5, Brier score, ROC-AUC, calibration curve, ROC curve and permutation importance on validation | Margin errors, win accuracy, log loss and Brier score of the margin model |
| 6 | Player production: ridge **and random forest**, against the mean of the last 10 games. The best mean MAE of the 3 targets on validation wins. | Ridge only |
| 7 | Starting fives: ridge with 1 term for each starter (+1 home, -1 away), and a second version with 1 term for each whole five. Baseline: mean home margin. The best validation RMSE wins. Only games with exactly 5 distinct starters on each side. | None |
| 8 | Selected models are fitted again on train + validation, then fixed for the test | Check `TrainingService` and make it do this |

## What to build

### Part 1: who wins (items 1 to 5, 8)

1. **ML service:** add the algorithms `logistic_regression`, `random_forest` and `gradient_boosting` (classifiers), and `random_forest` for regression. Keep the service generic: no basketball. Imputation by the median, missing-value flags and scaling (for the logistic model) are fitted on the train rows, as in the report. Update `docs/ML_SERVICE.md` and the ML tests.
2. **Elo:** compute it in `backend/src/features/` from earlier days only, and add `diff_elo` and the Elo win probability to `game_features` (`database/init/schema.sql`). Add them at the end of the table, in a pull request of their own, and follow "Schema changes" in [README.md](README.md). Add a leakage test: a result on the same day or later must not change the value.
3. **Inputs:** add the missing differences so that the classifiers get the 46 inputs of the report. Keep the 13 inputs of `game_result`, because the planner needs a margin.
4. **Training:** add the specs to `training.models` in `config.yaml`. `TrainingService` picks the best classifier on validation log loss, fits it again on train + validation, and saves the versions with all the metrics of item 5 and the 2 baselines.
5. **Team rating in the margin model:** the meeting of 28 December found that a team rating raises the winner accuracy from 66.9% to 68.5% (see `docs/MEETING_2026-12-28.md`, section 6). If `diff_elo` gives the same gain, add it to `game_result` and train again. Write the new numbers into `docs/MODELS.md`.
6. **Which win chance the app shows:** keep the margin model for the Game plan, because a plan changes the margin. Show the classifiers on the Models page with the comparison table of the report. If the team wants the Predictions page to use the best classifier, keep the `WinChance` dataclass the same.

### Part 2: player production (item 6)

1. Add the random forest candidate to `player_performance`.
2. Select ridge or random forest on the mean validation MAE, against the last-10 baseline.
3. Show both on the Models page.

### Part 3: starting fives (item 7) and the contract with Pedro

1. Build the starter rows: +1 for each home starter and -1 for each away starter. The target is the home margin. Exclude a game that has not got 5 distinct starters on each side, and count the exclusions. The 2021-22 starters have a gap in the data, so say so on the Models page.
2. Fit the 2 versions (players, players + fives) with ridge. Select by validation RMSE against the mean home margin.
3. Give `LineupService.coefficients(team_id, game_id) -> dict[str, float]` as agreed in [README.md](README.md). Pedro adds the term to the rotation objective.
4. Show the biggest and the smallest coefficients on the Models page, like figure (b) of `desempenho.tex`.

### Part 4: frontend (Models page only)

- Add a tab or a switch for each model family: Who wins (the 3 classifiers and 2 baselines), Margin, Players (ridge and random forest), Starting fives.
- Draw the calibration curve, the ROC curve and the permutation importance as small SVG charts (no chart library, see `frontend/src/components/charts.tsx`).
- The page must fit the window with no page scroll on screens wider than 1,100 pixels.

### Part 5: guides

Do not change `latex/`. The report is updated at the end, from these guides.

- Update `docs/MODELS.md`, `docs/RESULT_PREDICTION.md`, `docs/PERFORMANCE_EVALUATION.md` and `docs/ML_SERVICE.md`.
- For each model, write down the settings, the selection rule, the validation and test results of the app, and how they compare with the results of the scripts. The report needs these numbers later.
- Update the 2 rules in `AGENTS.md` about the ML service and the models.

## Order and time

| Day | Work |
|---|---|
| 29 Dec | Agree on the contract with Pedro. Part 1, steps 1 and 2. |
| 30 Dec | Part 1, steps 3 to 6. Open the first pull request. |
| 31 Dec | Parts 2 and 3. Open the second pull request. |
| 1 Jan | Part 4 and the guides. |
| 2 Jan (freeze) | Fixes only. |

If time runs out, cut in this order: the random forest for players first, then the version of the starting fives with whole fives. Never cut the Elo baseline or the classifiers, because the report's research question 1 needs them.

## Prompt for Claude Code

```
Read AGENTS.md, docs/handoff/README.md and docs/handoff/ALLEN.md. I am Allen. I own the
prediction models. Work on my branch feature/report-models.

Goal: the app must run every prediction model that the report defines
(latex/seccoes/previsao_resultados.tex and desempenho.tex), with the same settings,
baselines and metrics, and the Models page must show them.

Start with Part 1 of ALLEN.md: add logistic regression, random forest and gradient boosting
to the ML service (ml/), keep it generic, and add Elo to game_features with a leakage test.
Take the logic from scripts/train_results.py. Keep the game_result margin model, because the
planner needs a margin.

Do not change latex/. Change only the files that README.md gives to me. For a shared file, add lines only.
Keep the contract LineupService.coefficients(team_id, game_id) -> dict[str, float].
Run all the checks of AGENTS.md for each part you change, and test in the running app
(docker compose up -d --build).

Schema rules (database/init/schema.sql), see "Schema changes" in README.md: only I change
it; add columns at the end of a table or add tables, never rename, drop, reorder or retype;
put each new column in schema.sql and in the PreparationService frame in the same pull
request; 1 pull request for each schema change, titled "Schema: ...", and tell Pedro before
it is merged. After each schema change: docker compose down -v, docker compose up -d --build,
POST /preparation, then python src/train.py. Do not commit until I ask.
```
