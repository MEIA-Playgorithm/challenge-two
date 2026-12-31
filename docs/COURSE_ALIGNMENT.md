# Course alignment: PLNTDIA and AAUTIA

This guide checks the project methods against the course material of PLNTDIA (planning and decision) and AAUTIA (machine learning). The source is the course PDFs in the team OneDrive (`PLNTDIA\conteudo` and `AAUTIA\conteudos`). We read them on 2026-12-02. Page numbers are PDF page numbers. Some slides are images only, so their content may be missing.

## Summary

- **AAUTIA:** The course is strong on data. It teaches preprocessing, the pipeline, the season split, leakage rules, refit and the metrics of regression and classification. Lectures 04 to 08 add classifiers, trees and ensembles, unsupervised learning, association rules and reinforcement learning. We read them on 30 December 2026.
- **PLNTDIA:** The slides cover GA (genetic algorithm) and TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution) well. They do not cover CP-SAT or the horizon maths. The MDP (Markov decision process) is in the syllabus, and AAUTIA lecture 08 teaches it. Decision making is 45% of the syllabus.
- **The app today:** Linear regression predicts the margin, ridge regression predicts the players, and k-means groups them in roles. A GA with a local search plans the minutes, and 3 MDPs plan the order, the last quarter and the next games. AHP (Analytic Hierarchy Process) sets the priorities of the coach. The other taught methods are in studies that compare them with the ones of the app ([the search methods](SEARCH_METHODS.md), [Q-learning](Q_LEARNING.md), [the model families](MODELS.md#why-a-linear-model)). TOPSIS is not used.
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

The status says how well the project uses what the course teaches. "Study" means that we tested the method and the app does not use it.

| Topic | Evidence in the project | Status | Course source |
|---|---|---|---|
| Linear regression | The home margin, with 16 inputs. The win chance is the normal probability of a margin above 0, which is not in the slides. | In the app | Lecture 03 p.4-11 |
| Ridge, Lasso and elastic net | Ridge predicts the players. For the margin, none of the 3 beats the linear model. The best winner method is an elastic net. | In the app and study | Guide 5 p.2; Lecture 02 p.30 |
| Polynomial features | Squares and products of the inputs make the margin worse by 0.12 points. | Study | Lecture 03 p.18-19 |
| Logistic regression | A candidate of the winner methods | Comparison | Lecture 03 p.28-32 |
| k nearest neighbours, support vectors | Both tested for the margin. Support vectors tie with the linear model, and the neighbours are worse. | Study | Lecture 04 p.3-8, p.17-25 |
| Naive Bayes | Not used. The inputs repeat each other, which breaks its assumption: a quick test gave a log loss of 2.75. | Left out | Lecture 04 p.9-16 |
| Decision tree | A candidate of the winner methods and of the margin. It is worse than the Elo rating alone. | Comparison and study | Lecture 05 p.3-22; Guide 6 p.1 |
| Bagging, random forest and boosting | Candidates of the winner and player methods, and of the margin | Comparison and study | Lecture 05 p.23-49; Guide 6 p.2 |
| Stacking | Trained on out-of-season predictions. It is worse than the linear model by 0.03 points. | Study | Lecture 05 p.50-54 |
| Neural network | 1 small network for the margin, worse by 0.11 points | Study | Lecture 05, last part |
| Imputer, scaler and pipeline: the mean in the app, the median with a missing indicator for the classifiers | Each fit learns them from its train rows only. | In the app | Lecture 01 p.37-43; Lecture 02 p.36; Guide 2 p.2 |
| Season split, leakage checks and refit | 3 checks in each training. The test season is scored once for each choice. | In the app | Lecture 01 p.54-57; Lecture 02 p.33-39 |
| Cross-validation in time order | 4 rolling seasons choose the winner method and the inputs of the margin model. | In the app | Lecture 02 p.34-35, p.40 |
| Hyperparameter search | A grid for each family. For the margin, each scored season has its own search inside its train rows. | Study | Lecture 02 p.38; Guides 5 and 6 p.1 |
| Bias, variance and learning curves | Learning curves on the Trust page, and the train error against the error on new seasons for each family | In the app and study | Lecture 02 p.25-31 |
| Multicollinearity | Variance inflation factors. The app adds up the inputs that repeat each other before it shows a reason. | In the app and study | Lecture 03 p.11 |
| MAE, RMSE, R2 and log loss | In each version of a model | In the app | Lecture 03 p.24-32 |
| Confusion, precision, recall, F1 and ROC AUC | On the Trust page for the winner methods, and for the margin model in the study | In the app | Lecture 04 p.26-34 |
| Precision and recall curve | Its area, 0.743. The classes are nearly balanced (55% home wins), so the curve adds little. | Study | Lecture 04 p.34 |
| Calibration, Brier score | The calibration is on the Trust page. We compared 5 ways to turn a margin into a chance. | In the app and study | Not in the slides as a method. Lecture 04 p.5 and p.12 warn that scores may not be calibrated. |
| Rolling averages, Elo and the impact of the squad | From earlier games only | In the app | Principle only: use earlier data (Lecture 01 p.45) |
| Association rules (Apriori, support, confidence and lift) | Who shares the court, from 190,382 real stints. The rules hold later, but they are habits of the coach and not a gain. Read [PAIRS.md](PAIRS.md). | Study | Lecture 07 |
| Markov decision process | The substitution order and the next games. The decisions service solves it exactly, because the model is known. | In the app | Lecture 08 p.11, p.21 |
| Q-learning | A study on the rest of the starters in the last quarter. The exact solution is better there. Read [Q_LEARNING.md](Q_LEARNING.md). | Study | Lecture 08; Guide 7 |
| K-means, scaling, choice of K, silhouette, stability and PCA | 3 groups give the player roles. Hierarchical clustering, Gaussian mixtures and DBSCAN are in the study. Read [MODELS.md](MODELS.md#player-roles). | In the app and study | Lecture 06; Guide 4 |

Read [why a linear model](MODELS.md#why-a-linear-model) for the numbers of the margin.

### Gaps

1. **No random k-fold.** The course asks for k-fold (Lecture 02 p.35; Guide 3 p.4). A random split leaks the future, so we use rolling seasons: 4 for the winner methods and the margin model, 5 in the test of the ridge penalty, and 2 in the evidence of each training. Read [MODELS.md](MODELS.md).
2. **Hyperparameter search.** The course teaches it (Guides 4-7 p.1; Lecture 02 p.38). A grid of 7 ridge penalties over 5 rolling seasons shows that the penalty changes nothing up to 1,000 for the players, so we keep 1. For the margin, 43 settings of 12 families do not beat the linear model.
3. **Diagnostics.** The Models page shows residuals, calibration, the ROC curve, an ablation, learning curves (Lecture 02 p.29) and leakage tests. The outlier analysis (Guide 1 p.1) is in [MODELS.md](MODELS.md): the models keep the outliers. Overlapping windows may be correlated (Lecture 03 p.11).
4. **No stratification.** Guide 3 p.4 says to always stratify, but a time split cannot. Document this with Lecture 01 p.57 ("respect groups and time").

### Taught methods that fit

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
| Finite-horizon MDP (Bellman) | Covered | AAUTIA 08 p.10-16 and p.21 teach the Markov property, the MDP, the discount and the Bellman equation. The app has 3: the substitution order (1 MDP for each quarter), the rest of the starters in the last quarter and the effort of the next games. The decisions service solves them exactly by backward dynamic programming. The transitions of the last quarter come from real games. The contexts of the substitution order and their chances are assumptions. |
| Q-learning, exploration and policy evaluation (standalone script only) | Covered | AAUTIA 08 p.22-39. A study on the last quarter, not a part of the app. Read [Q_LEARNING.md](Q_LEARNING.md). |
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
| 04 | Classification and Evaluation |
| 05 | Decision Trees and Ensembles |
| 06 | Unsupervised Learning |
| 07 | Association Rules |
| 08 | Reinforcement Learning |
| Guide N | PL Guide N |
| footbal.pdf | AI Football Manager proposal (a student proposal, not a course rule) |

## Open questions for the professors

1. Is the MDP (sequential decision model) taught this year? FUC lists it, but APR p.8 does not.
2. Is one validation season enough, or is temporal cross-validation required?
3. Does the NBA domain fit the team-domain rule? Team 05 is listed under "Entretenimento e Jogos Digitais" (AAUTIA 00 p.16).
4. The PLNTDIA material is labelled 2025-2026, and AAUTIA is 2026-27. Is the PLNTDIA folder current?
