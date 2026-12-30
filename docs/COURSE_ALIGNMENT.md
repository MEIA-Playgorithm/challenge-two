# Course alignment: PLNTDIA and AAUTIA

This guide checks the project methods against the course material of PLNTDIA (planning and decision) and AAUTIA (machine learning). The source is the course PDFs in the team OneDrive (`PLNTDIA\conteudo` and `AAUTIA\conteudos`). We read them on 2026-12-02. Page numbers are PDF page numbers. Some slides are images only, so their content may be missing.

## Summary

- **AAUTIA:** The course is strong on data. It teaches preprocessing, the pipeline, the season split, leakage rules, refit and regression metrics directly. It is weak on evaluation practice: no cross-validation, no hyperparameter search and no diagnostics.
- **PLNTDIA:** The slides cover GA (genetic algorithm) and TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution) well. They do not cover CP-SAT, the MDP (Markov decision process) or the horizon maths. Decision making is 45% of the syllabus.
- **The app today:** The team agreed on 4 methods: linear regression, ridge regression, a GA and an MDP. AHP (Analytic Hierarchy Process) sets the priorities of the coach. TOPSIS, linear programming, tabu search and CP-SAT are not in the app. CP-SAT stays in the reference scripts (`scripts/`).
- **Both subjects:** Both ask for one combined challenge: "Combine machine learning, planning and decision-making" (AAUTIA 00 p.8; PLNTDIA FUC p.11).

## Assessment

Both subjects use the same split. The challenge is 50% (blog 10%, report or paper 30%, demo 50%, pitch 10%). The individual exam is 50%. Each part needs at least 7.5 out of 20 (AAUTIA 00 p.7, p.9; PLNTDIA FUC p.5-7, APR p.11).

Key dates (AAUTIA 00 p.10; PLNTDIA APR p.12):

| Item | Date |
|---|---|
| Paper v1 (state of the art) | 18 Dec |
| Final paper | 10 Jan |
| Demo | 11 Jan |
| Pitch | 14 Jan |

The PLNTDIA article rubric gives 35% to PLNTDIA-specific content: state of the art 15% and work description 20% (AV p.1). The pitch lasts 5 minutes with 1 presenter (INS p.1).

## AAUTIA: machine learning

| Our method | Status | Course source |
|---|---|---|
| Linear regression on the home margin (app) | Covered | Lecture 03 (regression). The win chance is the normal probability of a margin above 0, which is not in the slides. |
| Logistic regression (game result, reference scripts only) | Covered | Lecture 03 p.28-32 |
| Imputer, StandardScaler, Pipeline: the mean in the app, the median with a missing indicator in `scripts/` | Covered | Lecture 01 p.37-43; Guide 2 p.2 |
| Season split, leakage prevention, refit on train + validation | Covered | Lecture 01 p.54-57; Lecture 02 p.33-39 |
| MAE, RMSE, R2, log loss | Covered | Lecture 03 p.24-32 |
| Ridge (player model of the app, player and lineup models of the scripts) | Partial | Guide 5 p.2. Multi-output Ridge and ±1 coding are not taught. |
| Rolling-window and Elo features | Partial | Principle only: use earlier data (Lecture 01 p.45) |
| Running error of the predictions (accuracy, log loss, Brier, MAE, availability accuracy) | Partial | Accuracy, MAE and log loss are covered (Lecture 03 p.24-32). Brier is not in the material (next row). |
| K-means, scaling, choice of K, silhouette, stability and PCA for the player roles; hierarchical clustering, Gaussian mixtures and DBSCAN in the study | Covered | Lecture 06; Guide 4. Read [MODELS.md](MODELS.md#player-roles). |
| ROC-AUC, Brier | Not in the material | The classification metrics lecture is not in the folder (Lecture 03 p.28 defers it) |

### Gaps

1. **No random k-fold.** The course asks for k-fold (Lecture 02 p.35; Guide 3 p.4). A random split leaks the future, so we use rolling seasons: 2 in each training, and 5 in the test of the ridge penalty. Read [MODELS.md](MODELS.md).
2. **Hyperparameter search.** The course teaches it (Guides 4-7 p.1; Lecture 02 p.38). A grid of 7 ridge penalties over 5 rolling seasons shows that the penalty changes nothing up to 1,000, so we keep 1.
3. **Diagnostics.** The Models page shows residuals, calibration, the ROC curve, an ablation, learning curves (Lecture 02 p.29) and leakage tests. The outlier analysis (Guide 1 p.1) is in [MODELS.md](MODELS.md): the models keep the outliers. Overlapping windows may be correlated (Lecture 03 p.11).
4. **No stratification.** Guide 3 p.4 says to always stratify, but a time split cannot. Document this with Lecture 01 p.57 ("respect groups and time").

### Taught methods that fit

- Decision tree or random forest baseline (Guide 6).
- Lasso or ElasticNet for the 46 features (Lecture 01 p.46; Guide 5 p.2).
- Grouped split for unseen players (Lecture 01 p.54-55).

## PLNTDIA: planning and decision

| Our method | Status | Course source |
|---|---|---|
| GA for the starting five and the minutes (app; tournament, uniform crossover, mutation, elitism) | Covered | MP p.57-100. [DECISION_EVALUATION.md](DECISION_EVALUATION.md) compares it with the exact best plan. |
| Local search at the end of the GA (app) | Covered | MP p.19 (local search) and p.101-102 (memetic algorithms). [SEARCH_METHODS.md](SEARCH_METHODS.md) shows that it does most of the work. |
| Hill climbing with restarts, tabu search and simulated annealing (study only) | Covered | MP p.17-32. [SEARCH_METHODS.md](SEARCH_METHODS.md) gives them the same budget as the GA. |
| Greedy construction (study only) | Covered | RAP p.42-49 (heuristics) |
| Shadow prices of the rotation limits (study only) | Covered | LP p.18-28. [SEARCH_METHODS.md](SEARCH_METHODS.md#what-is-1-more-minute-worth) checks each price with a new plan. |
| AHP weights with the consistency ratio | Covered | MC p.30-50. We use the geometric mean of the rows and the slides use the mean of the normalized columns. For 3 criteria, ours is the exact eigenvector. The random index is 0.58. |
| Scores of the plans under 3 goals (app) | Covered | MC p.7 (choice and ranking) and p.23-29 (weighted sum). [GOALS.md](GOALS.md) also marks the plans that no weights can make the best. |
| Order of the trades by the Nash product (app) | Partial | TJ p.35-40 teaches the Nash equilibrium, where each side chooses alone. We use the Nash bargaining solution, where 2 sides agree. It is another model of the same author and it is not in the slides. |
| Weighted production objective | Covered | RAP p.36-38; MC p.23-29 |
| Sensitivity of the plan and of the substitution order to their settings | Partial | LP p.18-28 teaches it for linear programming. We change 1 setting at a time and plan the same games again. Read [DECISION_EVALUATION.md](DECISION_EVALUATION.md). |
| CP-SAT rotation (standalone script only; removed from the backend) | Partial | Constraint scheduling PA p.39-43; Branch and Bound MP p.3-8; LP p.4-8. CP-SAT itself is not taught. |
| Fixed and greedy policy baselines | Partial | Heuristic scheduling rules RAP p.49 |
| Horizon plan (CP-SAT, standalone script only; removed from the backend) | Partial | Scheduling PA p.39-51. The win-count convolution and the priority weight are not in the slides. |
| Finite-horizon MDP (Bellman) | Syllabus only | FUC p.2 lists sequential decision models; no slides. The app has 3: the substitution order (1 MDP for each quarter), the effort of the next games and the rest of the starters in the last quarter ([CLOSING.md](CLOSING.md)). The decisions service solves them exactly by backward dynamic programming. In the substitution order, the contexts and the transition matrix are assumptions. In the last quarter, the moves of the lead come from real games. |
| Monte Carlo simulation of the season wins, with an exact check | Partial | TJ p.30-32 teaches Monte Carlo tree search, which uses random simulations inside a game tree. We use only the simulations. We simulate 10,000 seasons (seed 42), each with 1 strength shift of the team, and compare them with the exact distribution. The Poisson-binomial distribution is not in the slides. |

### Gaps

1. **Cite the taught base.** Present the MDP as a sequential decision model. Present the CP-SAT of the scripts as an extension of LP (linear programming) and Branch and Bound.
2. **Little use of the decision-making block.** The block is 45% of the syllabus (FUC p.2). AHP with a consistency ratio under 0.1 (MC p.30-50) sets the priorities. Frame the backend layers with the DSS (decision support system) components (SAD p.10-15). Frame the rotation and in-game changes with decision types (DM p.8-25).

### Taught methods that fit

- Shortest path as a check of the Bellman recursion (LPN p.32-42).
- Monte Carlo to check the win distribution (TJ p.30-35). The app uses it for the expected wins.

## File keys

PLNTDIA files:

| Key | File |
|---|---|
| FUC | FUC_PLNTDIA-2025-2026.pdf |
| APR | 0- Apresentação.pdf |
| AV | Avaliação dos artigos e blogs PLNTDIA.pdf |
| INS | Instruções para Pitches do MEIA.pdf |
| RAP | 1-Resolução Automática de Problemas |
| MP | 2-Metodos Pesquisa |
| PA | 3 - Planeamento Automático |
| TJ | 4 - Teoria de Jogos |
| DM | PLNTDIA-2-Decision Making |
| SAD | PLNTDIA-3-SAD_v1 |
| SADG | PLNTDIA - SADG |
| LP | PLNTDIA-4-Linear Programming (part1) |
| LPA | linear programming-assignment |
| LPN | linear programming-networkflow |
| MC | PLNTDIA-5-multicritério |

AAUTIA files:

| Key | File |
|---|---|
| 00 | Presentation 2026-27 |
| 01 | Introduction Data Preprocessing |
| 02 | Supervised Learning |
| 03 | Regression |
| Guide N | PL Guide N |
| footbal.pdf | AI Football Manager proposal (a student proposal, not a course rule) |

## Open questions for the professors

1. Is the MDP (sequential decision model) taught this year? FUC lists it, but APR p.8 does not.
2. Is one validation season enough, or is temporal cross-validation required?
3. Does the NBA domain fit the team-domain rule? Team 05 is listed under "Entretenimento e Jogos Digitais" (AAUTIA 00 p.16).
4. The PLNTDIA material is labelled 2025-2026, and AAUTIA is 2026-27. Is the PLNTDIA folder current?
