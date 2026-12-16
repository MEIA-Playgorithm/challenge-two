# Season game page: feature ideas

This guide lists the feature ideas for the game page on the Season page. We marked the ideas we chose for the first build. The page uses synthetic data. The code was in `frontend/src/pages/SeasonPage`. The new prototype in `frontend/` replaced that code, so this guide is a record of the earlier build.

## How the game page works

The game page has 3 layers:

| Layer | Job |
|---|---|
| Predict | The ML (machine learning) layer. It predicts only. |
| Decide | The decision layer. It decides only. |
| Evaluate | A new prediction made after the decision. |

Some features sit around the game and belong to no layer.

Ideas marked with a star (★) are "Chosen for the first build (2026-12-02)". Every idea lists its method.

## 1. Predict

| ID | Idea | What it shows | Method | Choice |
|---|---|---|---|---|
| P1 | ★ Prediction range | Each player's points as a range (for example 18 to 26), not one number. | Linear regression residuals, or the spread of several neural network runs. | Chosen for the first build (2026-12-02) |
| P2 | ★ Matchup view | Our 5 starters against their likely 5, with the predicted edge at each position. | Player model on both rosters. | Chosen for the first build (2026-12-02) |
| P3 | Win chance drivers | The top factors behind the win chance: rest, form, home and opponent strength. | Logistic regression coefficients times feature values. | Not chosen |
| P4 | Model comparison | Linear regression and neural network side by side, each with its error on this season's entered games. | MAE (mean absolute error). | Not chosen |
| P5 | Injury risk flag | Players with a high recent load. | Simple classifier on minutes and back-to-back games. | Not chosen |
| P6 | Score forecast | The predicted final score, with a range. | Regression on points for and against. | Not chosen |

**Status of P1:** Done in the first build, with synthetic data.

**Status of P2:** Done in the first build, with synthetic data.

## 2. Decide

| ID | Idea | What it shows | Method | Choice |
|---|---|---|---|---|
| D1 | ★ Coach presets | One-click weight sets: "Win now", "Rest stars" and "Develop young players". | TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution). | Chosen for the first build (2026-12-02) |
| D2 | ★ Lock and exclude | Mark a player as out or as a fixed starter. The genetic algorithm replans. | GA (genetic algorithm) with hard constraints. | Chosen for the first build (2026-12-02) |
| D3 | ★ Rotation timeline | The GA minutes as a 48-minute strip for each player. | GA output split into 4-minute blocks. | Chosen for the first build (2026-12-02) |
| D4 | Compare 2 plans | Plan A and plan B side by side. | 2 GA runs with different weights. | Not chosen |
| D5 | Pareto front | Plans that trade production against fatigue. | Multi-objective GA (NSGA-II style, Non-dominated Sorting Genetic Algorithm II). | Not chosen |
| D6 | Opponent-aware lineup | Starters chosen against the opponent's strongest position. | TOPSIS with a matchup criterion. | Not chosen |
| D7 | Rest planner | Rest a player tonight? It shows the cost now and the benefit in the next 3 games. | Small multi-game GA or decision tree. | Not chosen |

**Status of D1:** Done in the first build, with synthetic data. Since plan step 4.1, the presets are AHP (Analytic Hierarchy Process) pair matrices in `backend/config.yaml`. AHP turns each matrix into the TOPSIS weights and a consistency ratio.

**Status of D2:** Done in the first build, with synthetic data.

**Status of D3:** Done in the first build, with synthetic data.

## 3. Evaluate

| ID | Idea | What it shows | Method | Choice |
|---|---|---|---|---|
| E1 | ★ Plan vs default | The predicted margin of the chosen plan, the predicted margin of the default plan and the difference. | Lineup model. | Chosen for the first build (2026-12-02) |
| E2 | What-if | Change one player's minutes and see the predicted margin update. | Lineup and player models. | Not chosen |
| E3 | Fatigue after the game | Each player's fatigue after this plan and the effect on the next game. | Not set. | Not chosen |
| E4 | Risk score | One plan risk score from 0 to 100, built from fatigue, injury flags and back-to-back games. | Not set. | Not chosen |

**Status of E1:** Done in the first build, with synthetic data.

## 4. Around the game

| ID | Idea | What it shows | Method | Choice |
|---|---|---|---|---|
| G1 | ★ Post-game review | After you enter the result, the prediction against what happened, for the team and for players. It closes the learning loop. | Not set. | Chosen for the first build (2026-12-02) |
| G2 | Game notes | Free text saved with the game. | Not set. | Not chosen |
| G3 | Export plan | A printable or PDF (Portable Document Format) game plan. | Not set. | Not chosen |

**Status of G1:** Done in the first build, with synthetic data.
