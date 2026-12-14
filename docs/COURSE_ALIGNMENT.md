# Course alignment: PLNTDIA and AAUTIA

This guide checks the project methods against the course material of PLNTDIA (planning and decision) and AAUTIA (machine learning). The source is the course PDFs in the team OneDrive (`PLNTDIA\conteudo` and `AAUTIA\conteudos`). We read them on 2026-12-02. Page numbers are PDF page numbers. Some slides are images only, so their content may be missing.

## Summary

- **AAUTIA:** The course is strong on data. It teaches preprocessing, the pipeline, the season split, leakage rules, refit and regression metrics directly. It is weak on evaluation practice: no cross-validation, no hyperparameter search and no diagnostics.
- **PLNTDIA:** The slides cover GA (genetic algorithm) and TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution) well. They do not cover CP-SAT, the MDP (Markov decision process) or the horizon maths. Decision making is 45% of the syllabus. We use AHP and TOPSIS from it (plan step 4.1) and the assignment problem (plan step 4.2). We use 0/1 linear programming for the minutes (plan step 4.3). The decisions service solves it. Tabu search and the GA were part of step 4.3 and are removed.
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
| Logistic regression (game result) | Covered | Lecture 03 p.28-32 |
| Median imputer with missing indicator, StandardScaler, Pipeline | Covered | Lecture 01 p.37-43; Guide 2 p.2 |
| Season split, leakage prevention, refit on train + validation | Covered | Lecture 01 p.54-57; Lecture 02 p.33-39 |
| MAE, RMSE, R2, log loss | Covered | Lecture 03 p.24-32 |
| Ridge (player and lineup models) | Partial | Guide 5 p.2. Multi-output Ridge and ±1 coding are not taught. |
| Rolling-window and Elo features | Partial | Principle only: use earlier data (Lecture 01 p.45) |
| Running error of the predictions (accuracy, log loss, Brier, MAE, availability accuracy) | Partial | Accuracy, MAE and log loss are covered (Lecture 03 p.24-32). Brier is not in the material (next row). |
| ROC-AUC, Brier | Not in the material | The classification metrics lecture is not in the folder (Lecture 03 p.28 defers it) |
| Neural network (planned MLPRegressor) | Not in the syllabus | 00 p.4 lists no neural networks; Guide 7 p.2-4 has one MLPClassifier example |

### Gaps

1. **No cross-validation.** The course asks for k-fold (Lecture 02 p.35; Guide 3 p.4). A possible fix is rolling-season validation.
2. **No hyperparameter search.** The course teaches it (Guides 4-7 p.1; Lecture 02 p.38). We fix C=0.1 and alpha=1/100. A possible fix is a small grid search on the validation season.
3. **No diagnostics.** The course teaches residual plots (Lecture 03 p.27), learning curves (Lecture 02 p.29) and outlier analysis (Guide 1 p.1). Overlapping windows may be correlated (Lecture 03 p.11).
4. **No stratification.** Guide 3 p.4 says to always stratify, but a time split cannot. Document this with Lecture 01 p.57 ("respect groups and time").
5. **The Season page "neural network" is a synthetic formula.** Do not call it a neural network. footbal.pdf p.5 asks to keep real and simulated results apart.

### Taught methods that fit

- Decision tree or random forest baseline (Guide 6).
- Lasso or ElasticNet for the 46 features (Lecture 01 p.46; Guide 5 p.2).
- Confusion matrix (Guide 6 p.1) and calibration check (Lecture 01 p.14).
- Clustering of player roles and PCA (Guide 4).
- Grouped split for unseen players (Lecture 01 p.54-55).

## PLNTDIA: planning and decision

| Our method | Status | Course source |
|---|---|---|
| GA (tournament, uniform crossover, mutation, elitism) | Covered | MP p.57-100 |
| TOPSIS | Covered | MC p.22, p.51-60 |
| AHP weights with the consistency ratio | Covered | MC p.30-50 |
| Weighted production objective | Covered | RAP p.36-38; MC p.23-29 |
| Starting five as an assignment problem (0/1 linear programming) | Covered | LPA p.2-19. Plan step 4.2. The decisions service solves it with the OR-Tools linear solver (SCIP). |
| Minutes as 0/1 linear programming | Covered | LPA p.2-19 (the same 0/1 model as the assignment problem). Plan step 4.3. One binary variable for each allowed minute value of each player, solved with the OR-Tools linear solver (SCIP). It gives the exact optimum. |
| Tabu search for the minutes | Removed | MP p.27-32; LPN p.56-57. Plan step 4.3 used it, with tenure 7, 200 iterations and aspiration. We removed it from the backend. The exact linear program plans the minutes. |
| GA for the starting five and the minutes | Covered | MP p.57-100. Since 2026-12-14 the plan route sends the same problem to the 0/1 linear program (the exact plan in use) and to the GA, and reports the gap. On 10 random rosters the linear program took about 20 ms and the GA about 2 s, 1.6% to 8.7% below the optimum. |
| CP-SAT rotation (standalone script only; removed from the backend) | Partial | Constraint scheduling PA p.39-43; Branch and Bound MP p.3-8; LP p.4-8. CP-SAT itself is not taught. |
| Fixed and greedy policy baselines | Partial | Heuristic scheduling rules RAP p.49 |
| Rest over the next games (0/1 linear programming) | Covered | LPA p.2-19 (the same 0/1 model as the assignment problem). Plan step 4.5. One binary variable for each player and game, solved with the OR-Tools linear solver (SCIP, relative gap 0). The goal is value times game weight, with the rotation limits and the back-to-back rule as constraints. |
| Horizon plan (CP-SAT, standalone script only; removed from the backend) | Partial | Scheduling PA p.39-51. The win-count convolution and the priority weight are not in the slides. |
| Finite-horizon MDP (Bellman) | Syllabus only | FUC p.2 lists sequential decision models; no slides. Plan step 4.4: the MDP is now in the app as a sequential decision model for the substitution order. It reads the minutes plan and solves exactly by backward dynamic programming. On Boston at Detroit (2025-10-26) it gains 0.50 over the fixed timeline (95% interval 0.49 to 0.51). The contexts and the transition matrix are assumptions. |
| Monte Carlo simulation of the season wins, with an exact Poisson-binomial check | Covered | TJ p.30-35 (Monte Carlo). Plan step 5.3. We simulate 10,000 seasons (seed 42) with the win chances of the remaining games, and we compare the result with the exact distribution from a dynamic program. The largest gap is 0.6 points. The Poisson-binomial check is not in the slides. |
| NSGA-II and Pareto front (backlog) | Partial | Dominance only, MC p.13 |

### Gaps

1. **Cite the taught base.** Present CP-SAT as an extension of LP (linear programming) and Branch and Bound. Present the MDP as a sequential decision model.
2. **TOPSIS weights have no derivation.** The course teaches AHP (Analytic Hierarchy Process) with a consistency ratio CR < 0.1 (MC p.30-50). Addressed in plan step 4.1: AHP derives the weights from pair comparisons and shows the CR.
3. **TOPSIS criteria may be redundant.** Fatigue (cost) and rest (benefit) may overlap, which goes against MC p.11. Addressed in plan step 4.1: the check gives r = -0.42, so we kept both. We dropped availability as a criterion (r = 0.715 with fatigue).
4. **Little use of the decision-making block.** The block is 45% of the syllabus (FUC p.2). Frame the backend layers with the DSS (decision support system) components (SAD p.10-15). Frame the rotation and in-game changes with decision types (DM p.8-25).

### Taught methods that fit

- Assignment problem for starters (LPA p.2-19). Used since plan step 4.2.
- LP sensitivity analysis for weights and caps (LP p.18-28).
- Shortest path as a check of the Bellman recursion (LPN p.32-42).
- Tabu search (MP p.27-32; LPN p.56-57). Used in plan step 4.3 as a method for the minutes, next to the GA and linear programming. We removed it from the backend. 2-opt is not used.
- 0/1 linear programming for the minutes (LPA p.2-19). Used since plan step 4.3.
- Monte Carlo to check the win distribution (TJ p.30-35). Used since plan step 5.3: 10,000 simulated seasons, checked against the exact Poisson-binomial distribution.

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

1. Does a neural network count in AAUTIA?
2. Is the MDP (sequential decision model) taught this year? FUC lists it, but APR p.8 does not.
3. Is one validation season enough, or is temporal cross-validation required?
4. Does the NBA domain fit the team-domain rule? Team 05 is listed under "Entretenimento e Jogos Digitais" (AAUTIA 00 p.16).
5. The PLNTDIA material is labelled 2025-2026, and AAUTIA is 2026-27. Is the PLNTDIA folder current?

## Recommended priority

1. Derive TOPSIS weights with AHP. Done in plan step 4.1.
2. Add rolling-season validation and a small grid search.
3. Rename the synthetic "neural network" on the Season page, or replace it with a real MLP (multilayer perceptron) after question 1 is answered.
4. Add residual and calibration plots.
