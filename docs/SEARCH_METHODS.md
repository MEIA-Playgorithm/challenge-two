# Compare the search methods

**The answer in 3 lines:**

- For the plan of the app, an exact solver is simply better. It is faster and it proves that the plan is the best one.
- Our genetic algorithm (GA) found a plan with the best value in 60 of 60 problems of 2025-26. At the same budget, no other search method that we tried did as well.
- A search method pays off when the value of a plan is not a sum over the players. We tested 1 such case.

This guide explains the study. Read [how the GA plans](GAME_PLAN.md#how-the-genetic-algorithm-plans) first.

## The question

The app chooses who starts and how many minutes each player gets. The GA makes the plan. CP-SAT, an exact solver, makes the same plan faster ([the first test](DECISION_EVALUATION.md#genetic-algorithm-or-cp-sat)). So why use a GA?

## The test

- **Problems:** the plans of 30 real team games, each with at most 10 and at most 12 players. This gives 60 problems for each season.
- **Seasons:** we chose the settings on 2023-24 and checked the methods on 2024-25. We ran 2025-26 once, at the end.
- **Budget:** each method scores as many plans as our GA does in the same problem. The median is 239,389 plans. A plan counts each time that a method scores it, also inside the local search.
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
| Exact: CP-SAT | 100% | 0% | 0% | 0.03 s |
| Our GA | 100% | 0.00% | 0.00% | 0.18 s |
| Local search with restarts | 85% (74 to 95) | 0.86% (0.02 to 2.63) | 23.7% | 0.11 s |
| Simulated annealing | 55% (41 to 70) | 0.10% (0.05 to 0.15) | 1.1% | 1.01 s |
| GA without local search | 28% (17 to 42) | 0.50% (0.33 to 0.69) | 2.2% | 0.43 s |
| Hill climbing with restarts | 27% (16 to 39) | 0.30% (0.19 to 0.42) | 1.6% | 0.97 s |
| Greedy construction | 20% (7 to 36) | 1.50% (1.04 to 2.03) | 5.5% | 0.004 s |
| Tabu search | 3% (0 to 8) | 0.97% (0.71 to 1.23) | 3.7% | 0.93 s |
| Random search | 0% | 37.5% (30.9 to 44.3) | 114% | 0.34 s |

- **Our GA solves 15 points more problems than the local search alone** (5 to 26), and 45 points more than simulated annealing (30 to 59).
- **On 2024-25 the order at the top is the same.** Our GA solved 98%, the local search 75% and simulated annealing 58%.
- **60 of 60 is not a proof.** The real share can still be as low as about 95%. In 2024-25 the GA missed 1 plan of 60, by 0.12%.
- **The times are processor times of the code of this study.** The app uses plain Python without arrays, and its GA takes about 0.8 seconds.
- **The local search with restarts found no plan in 1 problem.** Its mean gap leaves this problem out.

### How fast each method gets close

The table shows the median gap after a number of scored plans, on 2025-26.

| Method | 10,000 | 50,000 | 100,000 | 200,000 |
|---|---|---|---|---|
| Greedy construction (stops after about 450) | 1.09% | 1.09% | 1.09% | 1.09% |
| Our GA | 8.80% | 0.64% | 0.00% | 0.00% |
| GA without local search | 6.45% | 2.07% | 0.84% | 0.36% |
| Hill climbing with restarts | 8.83% | 0.89% | 0.43% | 0.27% |
| Simulated annealing | 7.54% | 2.15% | 0.51% | 0.12% |
| Tabu search | 10.14% | 2.41% | 1.31% | 1.05% |

With a very small budget, the greedy plan is the best choice.

## Which part of the GA does the work?

We switched off 1 part at a time, on the 60 problems of 2024-25 with 2 seeds. The GA keeps its 3 runs of 34 generations.

| Part switched off | Mean gap without local search | Solved with local search | Plans scored with local search |
|---|---|---|---|
| None | 7.2% (6.3 to 8.1) | 98% (95 to 100) | 230,123 |
| Crossover | 19.0% (16.9 to 21.3) | 98% (96 to 100) | 276,098 |
| Mutation | 7.8% (6.9 to 8.7) | 98% (96 to 100) | 239,703 |
| Elitism | 9.8% (8.6 to 11.1) | 98% (96 to 100) | 248,836 |
| Selection | 48.5% (40.1 to 57.9) | 100% | 359,422 |
| Everything: only the best of 200 random plans, 3 times | 54.4% (41.5 to 68.2) | 99% (97 to 100) | 428,354 |

- **The local search finds the best plan.** With it, no operator of the GA changes the share of solved problems. The best of 200 random plans is a start that is good enough.
- **The evolution saves work.** Its plans start closer to the best one, so the search scores 46% fewer plans.
- **Without the local search, selection and crossover matter most.** Mutation adds nothing that we can see.
- **Two rows understate the gap.** With no selection 78% of the runs found a plan inside the limits, and with random plans only 14% did. The gap counts only these runs.

A GA with a local search is a memetic algorithm.

## Why the exact solver is so good here

The value of a plan is a sum: 1 number for each player and his minutes. Each extra minute of a player is worth a little less than the one before, and the limits only count minutes, players and starters.

So the problem is close to a network flow problem. We let a linear program split a player between 2 choices. In 289 of 290 plans of 2024-25 it split nobody, and its answer was the best plan. In the last one its value was 0.05% too high.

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

> For the plan that we have today, an exact solver is better, and we measured it. The GA gives a plan with the same value in 119 of 120 problems, in about 0.8 seconds. We keep it because it takes any score without a new model. Our test with strong pairs of players shows a case where that matters, but real pairs are not that strong. Most of the work comes from its local search, and the evolution saves nearly half of the search.

Do not say that the GA is needed, or that it is faster.

## What is 1 more minute worth?

A linear program also gives the shadow price of a limit: what the plan score gains when the limit gets 1 unit looser. We checked each price with a new exact plan, on 60 team games of 2024-25 with at most 10 players.

| Looser limit | Shadow price | Real gain in plan score | Real change in production | Plans that gain |
|---|---|---|---|---|
| 1 more minute for the star (above 36, or 32 when tired) | 0.26 (0.19 to 0.33) | 0.12 (0.06 to 0.17) | +0.17 (0.11 to 0.24) | 35% |
| 1 more place in the rotation (11 players) | 4.5 (3.4 to 5.7) | 3.8 (2.9 to 4.9) | -0.6 (-1.0 to -0.2) | 75% |

The star is the player with the most predicted production. We gave him 1 step of 4 minutes and divided by 4.

- **For a coach: in this model, more than 36 minutes for the star is worth almost nothing.** In 65% of the games the plan does not use the extra minutes. On average, 1 minute adds 0.17 production, about 0.005 points of margin.
- **An 11th player does not add production.** The plan score goes up only because it has a cost for each usual player who stays on the bench. So the 11th place keeps more players in their usual role, and costs a little production.
- **The price is a ceiling.** It was never below the real gain. It holds for the first small step, and a real step has 4 minutes.
- **The price of the place is a good guide.** It has the right sign in 97% of the plans. The price of the minute has it in 60%, so make the new plan before you use it.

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
.venv/bin/python scripts/study_rotation_prices.py problems_2024.json reports/rotation_prices_new
```

The results are in [reports/search_methods](../reports/search_methods/test.json) and [reports/rotation_prices](../reports/rotation_prices/metrics.json).
