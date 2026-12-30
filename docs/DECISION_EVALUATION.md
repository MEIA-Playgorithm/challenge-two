# Evaluate the decisions

This guide says how we test the decisions of the app on real games, and what the tests show. The Trust page shows the same results in the tab Decisions.

## Run the evaluation

Run it again after you train a model or change a planner. The database, the ML (machine learning) service and the decisions service must run, with trained models.

1. Go to the folder: `cd backend`
2. Run the script: `uv run python src/evaluate.py`

It uses most of the processor. The last run took 10 minutes, with 4 workers and 4 processes of the decisions service. It saves the results in `backend/evidence/decisions.json`, and `GET /evaluation` serves that file. The file is part of the repository, so the app shows the results without a new run. Rebuild the backend image to show a new file in Docker.

## The plan against the real minutes

We take 60 games of the 2025-26 season: 2 random games of each team, after its first 20 games. The seed is 42. The genetic algorithm (GA) plans each game with the forecasts of the day before.

**The value of a plan** is the minutes of each player times his real production per minute in that game:

```
rate = (real production + 10 x predicted rate) / (real minutes + 10)
```

The 10 extra minutes stop a few real minutes from deciding the rate. A player who did not play gives 0. The production uses the standard weights: points + 1.2 x rebounds + 1.5 x assists. We scale the real minutes of the coach to 240, because of overtime.

| Plan minus | Same players | Plan ahead | Day before only |
|---|---|---|---|
| Equal minutes | +8.5 (6.9 to 10.1) | 93% | +10.1 (7.4 to 12.6) |
| Best 5 play most | -0.4 (-2.4 to 1.2) | 52% | -1.0 (-3.9 to 1.8) |
| Predicted minutes | +2.6 (2.0 to 3.4) | 84% | +3.2 (2.2 to 4.2) |
| Real minutes of the coach | +0.7 (-0.5 to 2.1) | 54% | -19.4 (-25.6 to -14.3) |

The intervals hold 95% of 1,000 random draws of game days.

- **Same players:** the plan chooses from the players who played, as the coach did. This is the fair comparison. It has 56 games: in the other 4, a player with no forecast played. The plan beats 2 of the 3 simple rules. It shows no clear difference from the third rule or from the coach.
- **Day before only:** the plan knows the report of the day before and the games that each player missed. It gives 11% of its minutes to players who did not play. Before the rule for [absent players](#the-players-who-are-absent-without-a-report), it was 13%, and the plan was 23.3 below the coach. So lock the late absences and plan again before the game.

The 3 simple rules share the minutes between the players of the plan, with the same starters.

**Why "Best 5 play most" does so well.** This rule gives the 5 starters the most minutes that the limits allow, which is 36 for a rested player. The test counts a player as equally good in each minute, so it does not see that he gets tired. The plan has a cost for each minute away from his usual ones, so it does not push the starters that far. We did not lower this cost to win the test. A coach who accepts tired starters can lower the size of the rotation.

**This rule depends on the starters.** The starting-five coefficients help to choose the starters of the plan, and the rule uses the same starters. We scored the same 56 games with and without the coefficients:

| Weight of the starting-five coefficient | Mean production of the plan | Plan minus "Best 5 play most" |
|---|---|---|
| 0 | 211.71 | -3.2 (-4.9 to -1.6) |
| 1 (used) | 211.67 | -0.4 (-2.4 to 1.2) |

The plan did not get better. The rule got weaker, because it now gives 36 minutes to starters who produce less. So the row with weight 0 is the harder test, and the plan loses it.

**The weight of the forecast.** The plan was made with the predicted rates, so the 10 extra minutes help it a little. We tested other weights against the coach, with the same players:

| Extra minutes | Plan minus the coach |
|---|---|
| 0 | +0.1 (-2.2 to 2.7) |
| 10 (used) | +0.7 (-0.5 to 2.1) |
| 30 | +1.3 (0.2 to 2.5) |

Only the weight of 30, which trusts the forecast the most, puts the plan ahead. So we do not claim that the plan beats the coach.

This is a what-if, not a proof. It assumes that a player keeps his production per minute when his minutes change. The coach also chose the real minutes for reasons that the data does not hold, such as defence.

## The algorithms

| Test | Result |
|---|---|
| GA below the exact best plan, 116 plans | the same plan in all of them |
| Substitution MDP over a fixed order | +0.04% (0.03 to 0.05) |
| Substitution MDP over the best lineup of each block | +0.74% (0.69 to 0.78) |
| Chance of 3 wins in 5 games, 20 plans | MDP 52.1%, both fixed plans 52.0% |

- **The chance of 3 wins was 55.0% with the old win model.** The new model also counts the players of your own team who are absent without a report as missing. Read [the known limit](GAME_PLAN.md#the-win-chance).
- **The exact best plan** comes from dynamic programming over the players (`exact_plan.py`). It is only a yardstick. The app plans with the GA. The next section tests other rotation sizes.
- **The local search** of the GA comes from this test. Without it, the first GA was 4.1% below the best plan on average and 15.9% at worst. We chose the settings on 20 of the 60 games and checked them on the other 40.
- **The MDP (Markov decision process) values** are expected values inside the model. They are exact, because no lineup changes the game context. They are not real results. The gain over a fixed order is close to 0, for 2 reasons. Only 7% of the states have 2 or more lineups. And the settings that match real coaches make the MDP leave the usual order only when the game context pays for it. Part of this is by design: the reward pays for the usual order. Without the bonus the gain is +0.21%. With the first settings (cost 0.15, no bonus) it was +0.27%, but the orders were not realistic. So this step gives the coach a realistic order, and not more production.

## Genetic algorithm or CP-SAT

CP-SAT is the constraint solver of Google OR-Tools. The scripts use it, and the app uses the genetic algorithm (GA). We gave both of them the same 300 plan problems: 60 games of the validation season 2024-25, each with 5 sizes of the limits.

| Most players | Most minutes of a player | Plans | GA not the best | Worst gap of the GA | Median time, CP-SAT | Median time, GA |
|---|---|---|---|---|---|---|
| 7 | 36 | 59 | 0 | 0.00% | 0.02 s | 0.91 s |
| 8 | 36 | 60 | 0 | 0.00% | 0.02 s | 0.89 s |
| 10 | 28 | 60 | 0 | 0.00% | 0.01 s | 0.49 s |
| 10 | 36 | 60 | 0 | 0.00% | 0.02 s | 0.86 s |
| 12 | 36 | 60 | 5 | 0.46% | 0.02 s | 0.81 s |

- **CP-SAT is the better solver for this problem.** It proves the best plan every time, in 0.02 seconds. The GA needs 0.80 seconds and finds the same value in 294 of 299 plans. Its gap is 0.003% on average and 0.46% at worst.
- **1 problem has no plan.** CP-SAT proves it, and the GA only finds none.
- **Why the app keeps the GA.** The plans are the same in practice, and the coach cannot see a gap of less than 0.5%. The GA needs no solver library, and it shows its search in the app. It also accepts any score, and CP-SAT needs whole numbers and linear terms.
- **This test made the GA better.** With 1 run of 100 generations, it missed the best plan in 25 of the 299 plans, by 15.3% at worst. With 3 runs of 34 generations, it misses 5.

To run it again:

```bash
cd backend && uv run python src/study_plans.py --problems problems.json
cd .. && .venv/bin/python scripts/compare_solvers.py backend/problems.json reports/solvers_new
```

The results are in [reports/solvers](../reports/solvers/metrics.json).

## The settings on the validation season

The saved models learned from 2024-25, so `src/study_plans.py` fits its own models on the seasons before it. It plans 110 games of 2024-25, 4 for each team less the games with a player who has no forecast. The plan chooses from the players who played. The results are in `backend/evidence/plan_settings.json`.

| Setting | Value | Plan minus the coach | Change against the used value | Starters in common with the coach, of 5 | Minutes apart, mean for each player |
|---|---|---|---|---|---|
| Weight of the starting-five coefficient | 0 | +1.3 (-0.1 to 2.6) | +0.0 (-0.0 to 0.2) | 3.91 | 5.1 |
| Weight of the starting-five coefficient | 0.5 | +1.3 (-0.1 to 2.7) | +0.0 (-0.0 to 0.1) | 3.84 | 5.1 |
| Weight of the starting-five coefficient | 1 (used) | +1.2 (-0.1 to 2.6) | - | 3.75 | 5.1 |
| Weight of the starting-five coefficient | 2 | +1.2 (-0.1 to 2.6) | -0.0 (-0.1 to 0.1) | 3.55 | 5.1 |
| Cost of changing the usual minutes | 0.0125 | +6.0 (4.1 to 7.9) | +4.7 (4.0 to 5.6) | 3.68 | 6.3 |
| Cost of changing the usual minutes | 0.025 | +3.2 (1.6 to 4.8) | +2.0 (1.5 to 2.5) | 3.71 | 5.4 |
| Cost of changing the usual minutes | 0.05 (used) | +1.2 (-0.1 to 2.6) | - | 3.75 | 5.1 |
| Cost of changing the usual minutes | 0.1 | +0.1 (-1.2 to 1.4) | -1.1 (-1.5 to -0.8) | 3.74 | 5.0 |
| Bonus of a starter | 0 | +1.3 (-0.1 to 2.6) | +0.0 (-0.1 to 0.2) | 3.51 | 5.1 |
| Bonus of a starter | 0.05 (used) | +1.2 (-0.1 to 2.6) | - | 3.75 | 5.1 |
| Bonus of a starter | 0.1 | +1.3 (-0.1 to 2.7) | +0.1 (-0.0 to 0.2) | 3.85 | 5.1 |

- **The starting-five coefficient changes who starts and not the production.** So we keep the weight of 1 that the report defines. The plan agrees with the coach a little less with it: 3.75 starters of 5, against 3.91 without it.
- **A lower cost of changing the minutes gives more production in this test.** The test counts a player as equally good in each minute, so it cannot see that he gets tired. We keep the cost and say so.
- **The plan and the coach show no clear difference.** The result agrees with the one of the test season.

**Is the rotation realistic?** The table compares the shape of the plans with the real rotations of the same games:

| | Plan | Coach |
|---|---|---|
| Players who play | 9.6 | 10.7 |
| Most minutes of a player | 34.9 | 36.2 |
| Minutes of the 5 players who play most | 155 | 158 |
| Games with all 5 starters at 36 minutes or more | 0% | 0% |
| Games where a substitute plays more than a starter | 85% | 65% |

## The players who are absent without a report

The largest loss of a plan is a player who does not play. The injury report of the day before does not name them all. `src/study_absences.py` looks at the players who are not on the report, with 12 minutes or more in their last games. How often do they play after they missed some games in a row?

| Missed games in a row | Players, 2020-21 to 2023-24 | Played | Players, 2024-25 | Played |
|---|---|---|---|---|
| 0 | 54,674 | 95% | 13,792 | 96% |
| 1 | 2,370 | 65% | 682 | 68% |
| 2 | 849 | 45% | 202 | 52% |
| 3 | 526 | 43% | 119 | 44% |
| 4 | 357 | 37% | 73 | 34% |
| 5 | 265 | 31% | 61 | 39% |

So the app counts a player as absent after 2 missed games with no report: from there, he is more likely to miss the game than to play it. The next table plans 180 games of 2023-24 and 179 games of 2024-25 with models of earlier seasons. It holds the change in production for each game against no rule, with the 95% interval. The last 2 columns are for 2024-25.

| Missed games that count as absent | Change, 2023-24 | Change, 2024-25 | Minutes that go to absent players | Rotation players wrongly left out, for each game |
|---|---|---|---|---|
| No rule | - | - | 12.6% | 0.00 |
| 5 or more | +1.7 (1.0 to 2.4) | +1.8 (1.0 to 2.6) | 11.8% | 0.06 |
| 4 or more | +2.1 (1.1 to 3.1) | +2.2 (1.3 to 3.2) | 11.5% | 0.08 |
| 3 or more | +2.5 (1.4 to 3.8) | +2.7 (1.6 to 4.0) | 11.2% | 0.12 |
| 2 or more (used) | +3.0 (1.8 to 4.4) | +3.3 (1.9 to 4.8) | 10.8% | 0.25 |
| 1 or more | +2.6 (0.3 to 4.8) | +4.9 (3.0 to 6.8) | 9.8% | 0.62 |

- **We chose 2 on the seasons before 2024-25.** The season 2024-25 confirms the gain. There, 1 missed game gives even more. But 2 of 3 of those players come back, and on 2023-24 it gives less.
- **The rule makes mistakes.** It leaves out a player who comes back about once in 4 games. The coach knows better: the lock **Can play** brings him back.
- **It is still not the coach.** With the report and this rule, a plan of 2024-25 is 19 below the coach, who knows who plays. Without the rule it is 22 below.
- **The win model did not change.** Its input for the usual rotation follows the injury report only. With the new rule, its margin error on 4 seasons changes by less than 0.03 points, so we did not train it again.

## The substitution order against real coaches

`scripts/study_substitutions.py` rebuilds who was on court in the middle of each block, from the play-by-play of 6 seasons. It gives each rule the real minutes of a game and asks: how many players does the rule put in the block that they really played? The usual pattern and the settings come from 2019-20 to 2023-24. The season 2024-25 checks them. The results are in [reports/substitution_order_starter](../reports/substitution_order_starter/metrics.json).

| Order, 143 team games of 2024-25 | Players in their real block | Players who come on in a block | All 5 change at once | Blocks with no starter |
|---|---|---|---|---|
| Real coach | 100% | 2.1 | 3% | 4% |
| The players with the most blocks left | 61.4% | 2.7 | 12% | 4% |
| MDP with the first settings: cost 0.15, no bonus | 56.4% | 3.3 | 9% | 3% |
| Usual order of the app | 72.4% | 1.9 | 2% | 5% |
| MDP of the app: cost 0.5, bonus 0.05 | 72.5% | 1.8 | 1% | 5% |

- **The usual order gains 10.7 points** (10.4 to 11.1) over the rule with the most blocks left, in 2,316 team games of 2024-25.
- **The first settings made strange orders.** 1 block in a row cost a player 8% of his value, about 0.35, and a substitution cost only 0.15. So the MDP brought on 3.3 players in each block, and a real coach brings on 2.1.
- **The new settings come from the earlier seasons.** We tested 7 pairs of the cost and the bonus on 144 games of 2019-20 to 2023-24. The pairs with a bonus of 0.2, or with a cost of 0.5 and any bonus, give nearly the same result (74.2% to 74.3%). We chose the smallest bonus, so the MDP can still react to the game context.
- **A starter stays on court.** All the starters follow the same pattern, so the first version of this order often rested all of them together. Now 1 starter stays while the starters have minutes left. In 2,316 team games, all 5 players change in 2.4% of the blocks (6.1% before, and 2.4% for real coaches). The price is 0.9 points: 72.5% of the players are in their real block (73.4% before, in [reports/substitution_order](../reports/substitution_order/metrics.json)).
- **More spread is worse.** We also tested an order that spreads the rest of all the starters. It put 5 points fewer players in their real blocks, so we do not use it.

This test says that the order looks like the one of a coach. It does not say that the order wins more games.

## The 4 policies of the substitution order

A policy says which lineup plays in each state of the game. We compare 4 policies on the plans of the same 60 games. Each policy has the same states, lineups, chances and rewards. The plans use the injury report of the day before.

- **MDP:** the exact best policy.
- **Genetic algorithm:** the best of 5 runs, with the seeds 42 to 46.
- **Fixed order:** the lineup never reacts to the game context.
- **Best lineup of each block:** it takes the best reward now and does not look ahead.

| Policy | Expected value | Below the MDP | Worst game | Lost in 500 simulated paths |
|---|---|---|---|---|
| MDP | 204.35 | 0.00% | 0.00% | - |
| Fixed order | 204.28 | 0.04% | 0.11% | 0.08 (0.07 to 0.08) |
| Genetic algorithm | 203.99 | 0.18% | 0.32% | 0.36 (0.35 to 0.37) |
| Best lineup of each block | 202.86 | 0.73% | 1.18% | 1.50 (1.48 to 1.52) |

- **The simulation agrees with the exact values.** Each path is a random series of game contexts, with the seed 10042. All the policies get the same paths. The 95% interval holds only the error of the simulation. It says nothing about real games.
- **The differences are small.** A game has about 14,000 states. Only 7% of them have 2 or more lineups, because the plan already fixes the minutes. In 13 of the 60 games, a fixed order is as good as the MDP.
- **The values hold the order bonus.** So do not compare them with the values of another bonus or cost.
- **The MDP is the best one by design.** It solves the model exactly, so no policy can pass it. This test shows how much the other policies lose.

**The genetic algorithm of this test.** A chromosome has 1 gene for each state, and the gene is a legal lineup. The fitness is the exact expected value of the whole policy. The population has 40 policies and runs for 40 generations. It uses tournaments of 3, uniform crossover, a mutation rate of 0.1 and 2 elites. One run is 0.24% below the MDP on average. The app does not use this algorithm. It plans the minutes with another genetic algorithm.

**Other settings.** The table shows how far each policy is below the MDP:

| Chance that the context stays | Fatigue | Genetic algorithm | Fixed order | Best lineup of each block |
|---|---|---|---|---|
| 0.3 | 0 | 0.24% | 0.12% | 0.77% |
| 0.3 | 0.08 | 0.17% | 0.08% | 0.77% |
| 0.3 | 0.16 | 0.15% | 0.52% | 1.16% |
| 0.6 | 0 | 0.25% | 0.10% | 0.74% |
| 0.6 (used) | 0.08 (used) | 0.18% | 0.04% | 0.73% |
| 0.6 | 0.16 | 0.12% | 0.38% | 1.04% |
| 0.8 | 0 | 0.20% | 0.09% | 0.68% |
| 0.8 | 0.08 | 0.17% | 0.02% | 0.67% |
| 0.8 | 0.16 | 0.09% | 0.31% | 0.93% |

With the fatigue that we use, or less, the fixed order loses 0.12% or less. With twice the fatigue it loses 0.3% to 0.5%. The best lineup of each block always loses the most, because it does not see that a player gets tired later.

## The settings that people chose by hand

Some settings have no true value in the data, such as the cost of a substitution. We change 1 setting at a time and plan 30 of the games again, with the players who played.

| Setting | Used | Tried | Mean minutes that move, of 240 | Mean starters that change, of 5 | Production |
|---|---|---|---|---|---|
| Weight of a rebound | 1.2 | 0.6 | 2.1 | 0.0 | -0.3 (-0.9 to 0.2) |
| Weight of a rebound | 1.2 | 2.4 | 5.1 | 0.1 | +1.4 (0.7 to 2.2) |
| Weight of an assist | 1.5 | 0.75 | 1.5 | 0.1 | -0.2 (-0.6 to 0.1) |
| Weight of an assist | 1.5 | 3 | 4.5 | 0.0 | +0.6 (0.0 to 1.3) |
| Fit in another position | 0.8 | 0.6 | 0.0 | 0.0 | 0.0 (0.0 to 0.0) |
| Fit in another position | 0.8 | 1 | 0.8 | 0.8 | 0.0 (-0.1 to 0.0) |
| Bonus of a starter | 0.05 | 0 | 0.1 | 0.5 | 0.0 (0.0 to 0.1) |
| Bonus of a starter | 0.05 | 0.1 | 0.0 | 0.2 | 0.0 (0.0 to 0.0) |
| Cost of changing the usual minutes | 0.05 | 0.025 | 7.7 | 0.1 | +2.3 (1.4 to 3.6) |
| Cost of changing the usual minutes | 0.05 | 0.1 | 3.2 | 0.1 | -0.9 (-1.7 to -0.3) |

- **The plan is stable.** On average, no change moves more than 8 of the 240 minutes.
- **The starter bonus does little.** Without it, 0.5 of the 5 starters change on average. The starting-five coefficients now do most of the work of choosing the starters.
- **The settings are not tuned to this test.** A lower cost of changing the minutes and a higher weight of a rebound give a little more production here. The test does not see tired players, and a search on the test games would adjust the settings to these games. So we keep the values.

The substitution MDP is never behind the simple orders, whatever the value. With a larger bonus it is the same as a fixed order:

| Setting | Used | Tried | Over a fixed order | Over the best lineup of each block |
|---|---|---|---|---|
| Chance that the game context stays | 0.6 | 0.333 | +0.07% | +0.83% |
| Chance that the game context stays | 0.6 | 0.9 | +0.03% | +0.67% |
| Cost of a substitution | 0.5 | 0.25 | +0.12% | +0.76% |
| Cost of a substitution | 0.5 | 1 | +0.16% | +0.90% |
| Fatigue of each block in a row | 0.08 | 0 | +0.10% | +0.81% |
| Fatigue of each block in a row | 0.08 | 0.16 | +0.37% | +1.09% |
| Bonus of the usual order | 0.05 | 0 | +0.21% | +0.55% |
| Bonus of the usual order | 0.05 | 0.1 | +0.01% | +1.13% |

## How much a decision can change

`src/study_decisions.py` asks what each decision can gain at most. It uses the same 60 games of 2025-26 and chooses no setting. The results are in `backend/evidence/decision_study.json`.

**The win chance.** The table holds the change in percentage points, over 60 games:

| Change | Mean | Lowest | Highest |
|---|---|---|---|
| Our plan instead of the usual rotation | -1.8 | -9.2 | +0.8 |
| Our plan instead of equal minutes for the same players | +0.5 | +0.1 | +1.1 |
| The best player is out, and we plan again | -5.0 | -8.1 | -0.5 |

The usual rotation follows the injury report only. So it can hold a player whom the plan leaves out because he missed 2 games. The plan then counts him as missing, with the full price. In the game with the lowest value, that player is Luka Doncic. This explains most of the -1.8:

| Games | Number | Plan minus usual rotation, mean |
|---|---|---|
| With an absent player who has no report and usually plays 12 minutes or more | 33 | -3.1 |
| With no such player | 27 | -0.2 |

So the plan does not raise the win chance of the usual rotation in this test. With the old win model, the 3 means were +0.3, +1.2 and -2.1. The plans are the same. Only their value changed: minutes count less, and a missing player counts more.

So a plan matters less than who can play. The model learned the value of a rotation from the differences between teams. It cannot prove that a change of minutes causes a win.

**The substitutions, with more freedom.** The plan fixes the minutes, so the order has few choices left. We gave it more: a rotation of 7 players, and blocks of 2 minutes instead of 4. The table shows 16 games. In the other 4, no plan has 7 players.

| Blocks | States of a game | States with a choice | MDP over a fixed order | MDP over the best lineup of each block |
|---|---|---|---|---|
| 4 minutes | 628 | 19% | +0.08% | +0.55% |
| 2 minutes | 154,224 | 43% | +0.94% | +0.68% |

More freedom raises the gain: with blocks of 2 minutes, the MDP is 0.94% above a fixed order on average and 1.2% at most. The states grow by 246 times. With 10 players and blocks of 2 minutes, the largest quarter has more than 6 million states, in each of 10 plans that we counted. **This is why the plan fixes the minutes before the order.** The minutes carry most of the value, and 1 problem for both would be too large.

**The score.** The order of the app does not see the score. We added it to the last quarter of the 60 games. The new MDP maximizes the win chance, and its state holds the margin. The margin moves by chance with a spread of 5.0 points in each 4 minutes and keeps 97% of its value, as in 7,053 games from 2019-20 to 2024-25.

| Margin after 3 quarters | Best order for the score | Best order for the production | Usual order | Worst order |
|---|---|---|---|---|
| -10 | 14.05% | 14.05% | 14.04% | 13.98% |
| -5 | 29.60% | 29.58% | 29.58% | 29.49% |
| 0 | 50.24% | 50.21% | 50.22% | 50.11% |
| +5 | 70.81% | 70.78% | 70.80% | 70.70% |
| +10 | 86.21% | 86.19% | 86.20% | 86.14% |

These orders have no bonus for the usual order. Against the usual order, the score adds at most 0.04 points in any game, so we leave it out. The reason is simple: with fixed minutes, each lineup plays anyway, and only the order changes. The score matters more when the coach changes the minutes. Real coaches do: starters play 31.7 minutes on average in games that end within 5 points, and 26.7 in games that end with 21 or more. The app does not plan this change.

**The next games.** The goal is 3 wins in the next 5 games. "Same effort" gives each game the same share of the budget.

| Case | Windows | MDP | Same effort | Nearest game first | Most effort first |
|---|---|---|---|---|---|
| Rules of the app | 60 | 45.99% | 45.98% | 45.91% | 45.90% |
| Only the windows with a back-to-back | 42 | 44.11% | 44.10% | 44.03% | 44.02% |
| Best player out | 58 | 44.46% | 44.44% | 44.38% | 44.36% |
| 1 more effort of 24 minutes | 60 | 45.99% | 45.98% | 45.84% | 45.83% |
| Tighter budget: 30 for each game, 60 in a back-to-back | 54 | 46.39% | 46.24% | 46.35% | 46.33% |

Some windows are not in the table: with few players, no effort has a plan in every game. This leaves out 6 windows with the tighter budget and 2 with the best player out.

The MDP is never worse, but it adds only 0.01 points over the same effort. With the tighter budget it adds 0.15 points on average and 0.35 at most. The reason is the size of an effort: from `light` to `push`, the win chance of a game moves by 0.3 points on average. So the plan of the next games is useful to respect the limits of the players, not to win more games.

**Tired players from game to game.** The plan does not make a player worse after a hard game. We checked this on 70,661 player games from 2019-20 to 2024-25: after 10 minutes more than usual, the production per minute of the next game changes by -0.11% (-0.61 to 0.40). On back-to-backs it changes by -0.46% (-1.80 to 0.83), with 11,222 player games. Both intervals hold 0. Coaches already rest tired players, so this does not prove that load has no effect.

To measure the tired players, the moves of the margin and the minutes of the starters again, run `python scripts/study_game_data.py reports/game_data_new` from the repository root. The results are in [reports/game_data](../reports/game_data/metrics.json).

## The rest nights and plan B

`python src/study_rest.py` (from `backend/`) runs this test and saves `backend/evidence/rest_nights.json`. It chooses no setting of the app. The first 2 parts use the 60 games of 2025-26 of the other tests. Each interval holds 95%, from random draws of game days.

**Rest nights.** The 2 players with the most predicted minutes each miss 1 of the next 5 games. The best nights give 0.31 points more chance of the goal than the back-to-back, 0.39 more than random nights and 0.64 more than the worst nights. A night of the top player costs 4.60 points of win chance (4.29 to 4.90). [NEXT_GAMES.md](NEXT_GAMES.md#rest-nights) has the table. The win model scores its own choice here, so the gain cannot be below 0. The result is that it is small.

**Plan B against a simple repair.** In each game we take out each of the 3 players with the most planned minutes, 180 absences in all. One answer is a new plan. The other keeps the plan and shares his minutes in proportion, inside the limits. Both use only players who really played, and we value them with the real production per minute. The new plan gives 1.02 less production a game (-1.68 to -0.39), and it is better in 31% of the absences. The repair may use fractions of a minute and does not check the positions, which helps it a little.

**The price of an absence.** We take the first game that the best player of a team misses, with his name on the injury report. The model of each season saw only earlier seasons. It predicts the margin with him and without him, and we compare the drop with the real one.

| Seasons | Games | Predicted drop, old model | Predicted drop | Real drop | Gap left |
|---|---|---|---|---|---|
| 2021-22 to 2024-25 | 256 | 0.90 | 1.86 | 3.20 (1.63 to 4.80) | 1.33 (-0.25 to 2.91) |
| 2025-26 | 98 | 0.90 | 1.98 | 4.55 (1.70 to 7.51) | 2.57 (-0.23 to 5.52) |
| 2021-22 to 2024-25, no other regular out | 152 | 0.84 | 1.83 | 2.56 (0.52 to 4.70) | 0.73 (-1.38 to 2.88) |
| 2025-26, no other regular out | 59 | 0.90 | 2.04 | 4.87 (0.88 to 8.84) | 2.83 (-1.25 to 6.80) |

All the drops are in points of margin. The real drop is the prediction with him minus the real margin, so it moves a little with the model. A regular played 20 minutes or more in the game before. The old model had no input for [the missing players](MODELS.md#the-missing-players).

- **The model now counts about twice as much for a missing star.** In 2025-26 the gap fell from 3.81 to 2.57 points, about a third. In the 4 seasons before, it fell from 2.65 to 1.33, about half.
- **The price is probably still too low.** The gap is above 0 in each row. Its intervals now hold 0, so these games cannot prove it. The costs of the rest nights and of plan B can be low for the same reason.
- **Both inputs must change with the player.** With him, he is in the usual rotation and not in the missing production. Without him, it is the opposite. The study first changed only the usual rotation, and then it gave a false drop of 0.39 points.

A factor of 1.72 on the drop fits the first seasons. It was 3.94 with the old model. On 2025-26 it lowers the error of the margin from 11.51 to 11.40 points, but the interval of the change holds 0 (-0.42 to 0.19). The app does not use the factor.

## The ranges

The 80% range of the player model holds 81.3% to 81.8% of the real results of 2025-26, for each of the 4 targets. On the first games of 2026-27 it holds 80.9% to 85.0%.

## The final wins

For each season, we train the game model on earlier seasons only. From 3 dates, we predict the wins of the 30 teams and count the teams inside their 90% range.

| From | 2023-24 | 2024-25 | 2025-26 |
|---|---|---|---|
| Game 1 | 47% → 97% | 57% → 83% | 37% → 83% |
| Game 31 | 73% → 100% | 63% → 93% | 63% → 93% |
| Game 56 | 87% → 97% | 80% → 97% | 67% → 90% |

The first number counts the games as independent. The second one adds 1 strength shift for each team and season. We chose its spread, 4 points of margin, on 2023-24: of 9 values from 0 to 8, it has the lowest mean CRPS (continuous ranked probability score) over the 3 dates. The error of the model already holds this spread, so we take it out of the luck of each game. The win chances and the expected wins do not change. We saw the 3 seasons in the same run, so the later seasons are a check and not a blind test.

At game 1 the ranges are still too narrow, and the expected wins are off by 9 to 11. The model does not know the trades and signings of the summer. With 30 teams, each share has a standard error of about 3 to 9 points.

## Files

All the files are in `backend/src/`:

| File | What it holds |
|---|---|
| `evaluate.py` | The script: it samples the games, runs the parts at the same time and saves the results |
| `ai/evaluation/evaluation.py` | The types of the results |
| `ai/evaluation/decision_backtest.py` | The plan of each real game and the summaries |
| `ai/evaluation/real_value.py` | The value of the minutes with the real production |
| `ai/evaluation/exact_plan.py` | The exact best plan |
| `ai/evaluation/order_value.py` | The gain of the MDP over the 2 simple orders |
| `ai/evaluation/policy_comparison.py` | The 4 policies of the substitution order |
| `ai/evaluation/policy_tables.py` | The states of a game as tables, and the exact and simulated value of a policy |
| `ai/evaluation/genetic_policy.py` | The genetic algorithm that searches a policy |
| `ai/evaluation/sensitivity.py` | The plans and the orders with other settings |
| `study_plans.py` | The script that tests the settings on the validation season |
| `study_decisions.py` | The script that measures how much a decision can change |
| `study_rest.py`, `ai/evaluation/rest_study.py` | The rest nights, plan B against a simple repair, and the price of an absence |
| `ai/evaluation/score_order.py` | The order of the last quarter with the score in the state |
| `ai/evaluation/what_ifs.py` | The order with more freedom, the next games under other rules and the effect of a plan on the win chance |
| `ai/evaluation/range_coverage.py` | The coverage of the 80% ranges |
| `ai/evaluation/season_backtest.py`, `season_spread.py` | The final wins of past seasons |
