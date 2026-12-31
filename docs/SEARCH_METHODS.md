# Compare the search methods

**The answer in 3 lines:**

- For the plan of the app, an exact solver is simply better. It is faster and it proves that the plan is the best one.
- Our genetic algorithm (GA) found a plan with the best value in 58 of 60 problems of 2025-26, and in 60 of 60 of 2024-25. At the same budget, the best other search method found 10 of 60. With 10 times more scored plans, a simple local search with restarts found all 60.
- A search method pays off when the value of a plan is not a sum over the players. We tested 1 such case.

This guide explains the study. Read [how the GA plans](GAME_PLAN.md#how-the-genetic-algorithm-plans) first.

## The question

The app chooses who starts and how many minutes each player gets. The GA makes the plan. CP-SAT, an exact solver, makes the same plan faster ([the first test](DECISION_EVALUATION.md#genetic-algorithm-or-cp-sat)). So why use a GA?

## The test

- **Problems:** the plans of 30 real team games, each with at most 10 and at most 12 players. This gives 60 problems for each season.
- **Seasons:** we chose the settings on 2023-24 and checked the methods on 2024-25. We ran 2025-26 once, at the end.
- **Budget:** each method scores as many plans as our GA does in the same problem. The median is 26,822 plans. A plan counts each time that a method scores it, also inside the local search.
- **Best plan:** dynamic programming over the players gives the exact best value. CP-SAT gives the same value in all the problems.
- **Settings:** we tried 13 settings on 12 problems: 3 for hill climbing, 4 for simulated annealing, 4 for tabu search and 2 for the GA without its local search. The GA of the app keeps its own settings.

The methods are:

| Method | What it does |
|---|---|
| Random search | Tries random plans |
| Greedy construction | Builds 1 plan. Each step adds the start or the 4 minutes with the most value. |
| Hill climbing with restarts | Changes 1 or 2 random players and keeps each better plan. It starts again after 20,000 changes with no gain. |
| Simulated annealing | Also accepts worse plans, less and less often |
| Tabu search | Takes the best of 500 random changes, and does not go back to a choice that it just left |
| Local search with restarts | Takes the best of all the changes of 1 or 2 players, from random plans. The GA of the app ends with this search. |
| GA without local search | Selection, crossover, mutation and elitism only |
| Our GA | The GA of the app, with the local search at the end of its 3 runs |

## The results on 2025-26

The gap is how far the value is below the best plan. "Solved" means that the method found the best plan. The ranges are 95% intervals from random draws of game days.

| Method | Solved | Mean gap | Worst gap | Time |
|---|---|---|---|---|
| Exact: dynamic programming | 100% | 0% | 0% | 0.01 s |
| Exact: CP-SAT | 100% | 0% | 0% | 0.02 s |
| Our GA | 97% (92 to 100) | 0.01% (0.00 to 0.02) | 0.39% | 0.11 s |
| Greedy construction | 17% (3 to 30) | 2.03% (1.45 to 2.70) | 6.26% | 0.003 s |
| Local search with restarts | 8% (0 to 19) | 10.26% (0.91 to 21.68) | 43.93% | 0.01 s |
| Hill climbing with restarts | 3% (0 to 10) | 2.80% (1.96 to 3.71) | 8.11% | 0.09 s |
| Simulated annealing | 0% | 3.14% (2.29 to 4.18) | 12.44% | 0.10 s |
| Tabu search | 0% | 4.37% (3.49 to 5.33) | 11.60% | 0.09 s |
| GA without local search | 0% | 4.84% (3.88 to 6.00) | 15.52% | 0.04 s |
| Random search | 0% | 41.38% (34.45 to 49.48) | 138.46% | 0.03 s |

- **Our GA solves 88 points more problems than the local search alone** (78 to 97), and 97 points more than simulated annealing (92 to 100).
- **On 2024-25 the order is the same at the top.** Our GA solved 100%, the local search 27% and the greedy construction 23%.
- **The budget is part of the reason.** The GA needs few plans, so each other method gets few plans too. A local search from 1 random plan often needs more than the whole budget: it found a legal plan in only 28% of the problems. So we also gave them [10 times the budget](#with-10-times-the-budget).
- **The 2 plans that the GA missed** are 0.39% below the best one at most.
- **The times are processor times of the code of this study.** The app uses plain Python without arrays, and its GA takes about 0.7 seconds.
- **The mean gap counts only the problems where a method found a plan.** Random search found one in 95% of them.

**This study ran again on 31 December 2026.** The plan score has a new part since then: [the value of the players](GAME_PLAN.md#the-plan-and-the-win-chance-agree). With the score before it, the GA scored 239,389 plans and solved 60 of 60, and the local search solved 85%. Those results are in [reports/search_methods](../reports/search_methods/test.json).

### With 10 times the budget

The first test uses the budget of our GA, and that helps the GA. So we gave each other method 10 times as many plans, on the same 60 problems. Our GA keeps its own budget.

| Method | Solved, same budget | Solved, 10 times the budget | Mean gap, 10 times the budget |
|---|---|---|---|
| Our GA | 97% | 97% (not changed) | 0.01% |
| Local search with restarts | 8% | **100%** | 0.00% |
| Simulated annealing | 0% | 57% (42 to 71) | 0.08% |
| Hill climbing with restarts | 3% | 55% (38 to 72) | 0.08% |
| GA without local search | 0% | 23% (12 to 38) | 0.95% |
| Greedy construction | 17% | 17% | 2.03% |
| Tabu search | 0% | 3% (0 to 11) | 1.28% |
| Random search | 0% | 0% | 27.33% |

**So the GA is not the only way to a good plan.** It gets there with fewer plans. The local search does the last step in both methods. The evolution gives it a better start.

### How fast each method gets close

The table shows the median gap after a number of scored plans, on 2025-26.

| Method | 5,000 | 10,000 | 20,000 | 50,000 |
|---|---|---|---|---|
| Greedy construction (stops after about 340) | 2.10% | 2.10% | 2.10% | 2.10% |
| Our GA | 12.64% | 0.00% | 0.00% | 0.00% |
| Local search with restarts | - | - | - | 0.74% |
| GA without local search | 12.64% | 7.23% | 5.27% | 4.43% |
| Hill climbing with restarts | 13.09% | 7.13% | 4.03% | 2.16% |
| Simulated annealing | 13.53% | 9.33% | 4.75% | 2.88% |
| Tabu search | 19.54% | 9.02% | 4.38% | 4.03% |

With a very small budget, the greedy plan is the best choice.

## Which part of the GA does the work?

We switched off 1 part at a time, on the 60 problems of 2024-25 with 2 seeds. The GA keeps its 3 runs of 34 generations.

| Part switched off | Mean gap without local search | Solved with local search | Plans scored with local search |
|---|---|---|---|
| None | 6.1% (5.3 to 7.0) | 100% | 28,206 |
| Crossover | 18.1% (16.1 to 20.2) | 98% (93 to 100) | 31,930 |
| Mutation | 6.3% (5.5 to 7.1) | 100% | 28,248 |
| Elitism | 9.2% (8.0 to 10.8) | 99% (97 to 100) | 28,261 |
| Selection | 38.2% (30.9 to 47.1) | 98% (95 to 100) | 38,257 |
| Everything: only the best of 200 random plans, 3 times | 61.5% (42.5 to 83.2) | 98% (93 to 100) | 85,660 |

- **The local search finds the best plan.** With it, no operator of the GA clearly changes the share of solved problems. The best of 200 random plans is a start that is good enough.
- **The evolution saves work.** Its plans start closer to the best one, so the search scores 67% fewer plans.
- **Without the local search, selection and crossover matter most.** Mutation adds nothing that we can see.
- **Two rows understate the gap.** With no selection 93% of the runs found a plan inside the limits, and with random plans only 25% did. The gap counts only these runs.

A GA with a local search is a memetic algorithm.

## Why the exact solver is so good here

The value of a plan is a sum: 1 number for each player and his minutes. Each extra minute of a player is worth a little less than the one before, and the limits only count minutes, players and starters.

So the problem is close to a network flow problem. We let a linear program split a player between 2 choices. In 219 of 223 plans of 2024-25 it split nobody, and its answer was the best plan. In the other 4 its value was 0.28% too high at most.

Three ideas that sound like a reason for the GA are no reason:

- **"The win chance is not linear."** In the app it only grows with the margin, so for the same inputs the plan with the most margin also has the best win chance.
- **"A player gets tired."** A rule about the minutes of 1 player is still 1 number for each choice. The exact solver takes any such rule.
- **"The problem is too large."** It takes 0.01 seconds.

## A plan where the search pays off

The sum breaks when players change each other's value. We gave each pair of players a value for each minute that they share. We took the shared minutes as the product of their minutes divided by 48. CP-SAT can still state this problem, but it needs a product of 2 choices for each pair.

**The pair values are random numbers.** This tests the search, and says nothing about real players. A player makes about 0.9 production in a minute, and the typical size of a pair value was 0.03 or 0.1. We used 12 problems of 2024-25 for each size. CP-SAT had 1 thread and at most 30 seconds.

| Method | Small pair values: solved | Large pair values: solved | Large: mean gap | Large: median time |
|---|---|---|---|---|
| Our GA | 12 of 12 | 12 of 12 | 0.00% | 0.22 s |
| Best plan without pairs, then local search | 12 of 12 | 11 of 12 | 0.02% (0.00 to 0.05) | 0.05 s |
| Local search with restarts | 10 of 12 | 10 of 12 | 0.02% (0.00 to 0.06) | 0.22 s |
| Simulated annealing (at most 300,000 plans) | 8 of 12 | 10 of 12 | 0.04% (0.00 to 0.11) | 1.45 s |
| CP-SAT, first second | 8 of 12 | 6 of 12 | 3.84% (0.47 to 8.03) | 1.00 s |
| CP-SAT, to the end | 12 of 12 | 9 of 12 | 0.11% (0.00 to 0.25) | 2.47 s |
| Best plan without pairs | 8 of 12 | 0 of 12 | 0.84% (0.60 to 1.09) | 0.03 s |

"Solved" here means the best value that any method found, within 0.001%.

- **With small pair values, CP-SAT still wins the argument.** It proves the best plan in all 12 problems, in 0.4 seconds at the median.
- **With large pair values, the GA is better.** CP-SAT proved 8 of 12 plans. In the other 4, its own limit on the best value stayed 28% to 63% above the best plan known.
- **The gain is small.** A plan that ignores the pairs loses 0.8%. And 1 local search from that plan is nearly as good as the GA, in a quarter of the time.
- **A better model could help CP-SAT.** We tried 2 ways to write the products, on 3 problems of 2023-24 with both sizes of the pair values. We kept the way that proved 4 of these 6 plans in 10 seconds. The other one proved none. CP-SAT also works better with more threads.

**The real pair values are smaller than both sizes.** We measured them later on 190,382 real stints ([PAIRS.md](PAIRS.md)). Their spread is at most 0.018 production in a shared minute, and the best estimate is 0. So the case with small values is the closest one, and there CP-SAT proves every plan. We do not use pair values in the app.

## Why the app keeps the GA

Say this when someone asks "why a genetic algorithm?":

> For the plan that we have today, an exact solver is better, and we measured it. The GA gives a plan with the same value in 118 of 120 problems, in about 0.7 seconds. We keep it because it takes any score without a new model. Our test with strong pairs of players shows a case where that matters, but real pairs are not that strong. Most of the work comes from its local search, and the evolution saves two thirds of the search.

Do not say that the GA is needed, or that it is faster.

## What is 1 more minute worth?

A linear program also gives the shadow price of a limit: what the plan score gains when the limit gets 1 unit looser. We checked each price with a new exact plan, on 60 team games of 2024-25 with at most 10 players.

| Looser limit | Shadow price | Real gain in plan score | Real change before the cost of moved minutes | Plans that gain |
|---|---|---|---|---|
| 1 more minute for the star (above 36, or 32 when tired) | 2.81 (2.41 to 3.22) | 2.50 (2.07 to 2.92) | +2.88 (2.49 to 3.31) | 100% |
| 1 more place in the rotation (11 players) | 0.44 (0.15 to 0.79) | 0.16 (0.00 to 0.43) | -0.28 (-0.66 to 0.00) | 5% |

The star is the player with the most value in his usual minutes. We gave him 1 step of 4 minutes and divided by 4. "Before the cost" is the production plus the value of the players.

- **For a coach: in this model, the limit of 36 minutes holds the star back in every game.** The plan would always use more. This is a choice of ours: the model does not see that a star gets tired or hurt, so the limit protects him.
- **An 11th player adds nothing.** Only 5% of the plans use the place.
- **The price is a good guide.** It has the right sign in every plan for the star, and in 90% for the place. It is a little too high, because it holds for the first small step and a real step has 4 minutes.
- **The old score said the opposite.** Without the value of the players, 1 more minute for the star gained 0.12, and an 11th player gained 3.8 by keeping his usual role. The results are in [reports/rotation_prices](../reports/rotation_prices/metrics.json).

## Limits

- **The budget comes from our GA.** Another budget can change the order of the other methods.
- **Two settings are at the edge of what we tried:** the 20,000 changes of hill climbing, and both temperatures of simulated annealing. More tuning could make them better. The tuning used at most 150,000 plans for each problem.
- **Tabu search saw random changes.** A tabu search that looks at every change could do better.
- **1 seed for each problem** in the comparison, and 2 in the test of the parts.
- **The best plan is the best for the plan score.** It is not a proof that the team wins more. Read [the plan against the real minutes](DECISION_EVALUATION.md#the-plan-against-the-real-minutes).

## Run the study again

The ML service, the decisions service and the database must run for the first step:

```bash
cd backend
uv run python src/study_plans.py --season 2023 --problems ../problems_2023.json
uv run python src/study_plans.py --season 2024 --problems ../problems_2024.json
uv run python src/study_plans.py --season 2025 --problems ../problems_2025.json
cd ..
.venv/bin/python scripts/study_search_methods.py tune problems_2023.json reports/search_methods_new
.venv/bin/python scripts/study_search_methods.py compare problems_2024.json reports/search_methods_new
.venv/bin/python scripts/study_search_methods.py ablate problems_2024.json reports/search_methods_new
.venv/bin/python scripts/study_search_methods.py pairs problems_2024.json reports/search_methods_new
.venv/bin/python scripts/study_search_methods.py test problems_2025.json reports/search_methods_new
.venv/bin/python scripts/study_search_methods.py test problems_2025.json reports/search_methods_new --times 10
.venv/bin/python scripts/study_rotation_prices.py problems_2024.json reports/rotation_prices_new
```

The results are in [reports/search_methods_player_value](../reports/search_methods_player_value/test.json) and [reports/rotation_prices_player_value](../reports/rotation_prices_player_value/metrics.json).
