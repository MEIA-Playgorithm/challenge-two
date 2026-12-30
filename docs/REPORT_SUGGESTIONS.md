# Suggestions for the report

For the person who writes the report. We did not change `latex/`: it is the version that the team committed on 23 December. This guide lists what we found and what could go into the report.

All the text is ready in Portuguese in [report_suggestions.patch](report_suggestions.patch). To try it, run this from the repository root:

```bash
git apply docs/report_suggestions.patch
```

To take it back, run `git apply -R docs/report_suggestions.patch`. You can also copy single passages from the file. Nobody has compiled this text.

## 1. Statements that do not match the app

These matter most, because an examiner can compare the report with the demo.

| Where | The report says | The app does |
|---|---|---|
| `modelo.tex`, abstract | The same genetic algorithm shares the minutes between several games and estimates the expected wins | The genetic algorithm plans each game at 3 effort levels. A Markov decision process (MDP) then chooses the effort of each game. |
| `metodologia.tex`, last paragraph | The ML service trains and stores 3 models, one of them for availability | It trains 2: linear regression (margin) and ridge (players). The backend stores them. Availability comes from the injury report. |
| `metodologia.tex`, last paragraph | The backend solves the MDP | The decisions service solves it |
| `metodologia.tex`, last paragraph | The plan has 8 to 10 players | It has 5 to 10 by default, and the coach can change the maximum |
| `metodologia.tex`, last paragraph | The pages are *Predict* and *Decide* | The pages are Predictions and Game plan |
| `conclusoes.tex` | "seis elementos" | The report lists 5 authors |

## 2. Methods of the app that the report does not define

| Method | State in the report | Ready text |
|---|---|---|
| AHP (analytic hierarchy process), for the priorities of the coach | Not mentioned | 1 short passage and 1 reference (Saaty, 1980) |
| Linear regression for the margin | Only named in the abstract | 1 sentence with its 14 inputs |
| Genetic algorithm of the app | Named, not defined | Objective function and settings |
| Local search after the genetic algorithm | Not mentioned: we added it today | 1 sentence |
| MDP for the effort of the next games | Not mentioned | States, actions, transitions and reward |
| Substitution MDP of the app | `substituicoes.tex` defines the version of the scripts, which is different | 1 sentence with the differences. Read the list below, which is newer than the patch. |

Every method in `scripts/` is already defined.

### Where the planning of the app differs from the report

The app now has fatigue, the coefficient of the starting five and the 4 policies of the report. These differences stay:

| Topic | The report | The app |
|---|---|---|
| Solver of the minutes | CP-SAT (a constraint solver) | A genetic algorithm with a local search. The team chose to keep it and to add no solver. [DECISION_EVALUATION.md](DECISION_EVALUATION.md) compares it with the exact best plan. |
| Players in the plan | 8 to 10 | 5 to 10 by default |
| Terms of the plan | The value of the minutes and the coefficients of the starters | Also a small bonus for the usual starters, a cost for a change of the usual minutes and the fit of each position |
| Reward of a block | Uses minutes divided by 48 | Uses the production in real minutes, so the same substitution cost has a different weight |
| Game context | Continues through the game | Starts again as balanced in each quarter |
| Fatigue | Continues through the game | Starts again in each quarter, because each quarter has its own MDP |
| Next games | Gives more weight to close games | Maximizes the chosen goal over the effort levels. The closest rule in the app is the simple plan for the closest game. |


## 3. Results that could go in

The report now says that its results come from the scripts and not from the app. That stays true if nothing is added.

| Result | Value for the report | Source |
|---|---|---|
| Error of the 2 models of the app on 2025-26 | High: the report has no result of the app | Models page, [MODELS.md](MODELS.md) |
| The plan against the coach and 3 simple rules | High: it answers "are the decisions good?" | [DECISION_EVALUATION.md](DECISION_EVALUATION.md) |
| The genetic algorithm against the exact best plan | High for planning | The same guide |
| The gain of the 2 MDPs | Medium: small, and only inside the model | The same guide |
| The 4 policies of the substitution order | High: the app now repeats the comparison of the report on 60 games. The genetic algorithm is 0.19% below the MDP, the fixed order 0.02% and the greedy order 0.80%. | The same guide |
| Sensitivity to the settings that people chose | Low: 1 sentence is enough | The same guide |
| Learning curves and extreme values | Low | [MODELS.md](MODELS.md) |
| Range of the season wins | Low | [DECISION_EVALUATION.md](DECISION_EVALUATION.md) |

If the results go in, say these openly:

- The plan shows no clear difference from the real coach.
- For the winner alone, the app (68.0%), Elo (67.8%) and logistic regression (67.2%) are close. The gaps are smaller than the error of 1 season.

## 4. Small corrections

- The name of the course: "PLANTIA" in the report, "PLNTDIA" in the course files.
- `modelo.tex`: 2 sentences need a comma, and "documentadas" must be "documentada".
- `previsao_resultados.tex`: "HGB" is not explained. Write "gradient boosting".
- `rotacoes.tex`: "experimento" is Brazilian usage. Write "experiência".

## If there is time for only 3 things

1. Correct the statements of section 1.
2. Define AHP, the genetic algorithm and the effort MDP.
3. Add the table of the plan against the coach.
