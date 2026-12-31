# Evaluate the decisions

This guide says how we test the decisions of the app on real games, and what the tests show. The Trust page shows the same results in the tab Decisions.

## Run the evaluation

Run it again after you train a model or change a planner. The database, the ML (machine learning) service and the decisions service must run, with trained models.

1. Go to the folder: `cd backend`
2. Run the script: `uv run python src/evaluate.py`

It uses most of the processor. The last run took 4 minutes, with 4 workers and 4 processes of the decisions service. It saves the results in `backend/evidence/decisions.json`, and `GET /evaluation` serves that file. The file is part of the repository, so the app shows the results without a new run. Rebuild the backend image to show a new file in Docker.

## The plan against the real minutes

We take 60 games of the 2025-26 season: 2 random games of each team, after its first 20 games. The seed is 42. The genetic algorithm (GA) plans each game with the forecasts of the day before.

**The value of a plan** is the minutes of each player times his real production per minute in that game:

```
rate = (real production + 10 x predicted rate) / (real minutes + 10)
```

The 10 extra minutes stop a few real minutes from deciding the rate. A player who did not play gives 0. The production uses the standard weights: points + 1.2 x rebounds + 1.5 x assists. We scale the real minutes of the coach to 240, because of overtime.

| Plan minus | Same players | Plan ahead | Day before only |
|---|---|---|---|
| Equal minutes | +9.7 (8.0 to 11.3) | 95% | +8.6 (6.4 to 10.6) |
| Best 5 play most | +3.3 (2.0 to 4.6) | 73% | +3.3 (1.5 to 5.1) |
| Predicted minutes | +5.1 (4.0 to 6.2) | 91% | +4.3 (2.7 to 5.9) |
| Real minutes of the coach | +5.0 (3.4 to 6.8) | 79% | -7.4 (-13.9 to -1.7) |

The intervals hold 95% of 1,000 random draws of game days.

- **Same players:** the plan chooses from the players who played, as the coach did. This is the fair comparison. It has 56 games: in the other 4, a player with no forecast played. The plan beats the coach and the 3 simple rules, but 1 of these rules only with [its weaker starters](#the-starters-of-the-rule). Also read [the close games](#only-the-close-games) before you use this number.
- **Day before only:** the plan knows the report of the day before and [the chance that each player plays](AVAILABILITY.md). It still gives 6.1% of its minutes to players who did not play, and the coach knows who plays. So lock the late absences and plan again before the game.
- **The models of 31 December help here.** On 240 games of 2025-26, the plans with the news of the day before are 3.2 better than before (1.7 to 4.6). In the 3 seasons before it, the gain is close to 0: on 360 games, the plans go from 9.2 to 9.1 behind the coach. So 2025-26 may be a lucky season for this change.

The 3 simple rules share the minutes between the players of the plan, with the same starters.

**"Best 5 play most" is the hardest simple rule.** It gives the 5 starters the most minutes that the limits allow, which is 36 for a rested player. The test counts a player as equally good in each minute, so it does not see that he gets tired. That helps the rule, and it helps our plan too.

### The starters of the rule

**This rule depends on the starters.** The starting-five coefficients help to choose the starters of the plan, and the rule uses the same starters. We scored the same 56 games with and without the coefficients. This test ran with the models of the morning of 31 December:

| Weight of the starting-five coefficient | Mean production of the plan | Plan minus "Best 5 play most" |
|---|---|---|
| 0 | 216.56 | +0.5 (-0.8 to 2.0) |
| 1 (used) | 216.51 | +3.3 (1.8 to 4.8) |

The plan did not get better. The rule got weaker, because it now gives 36 minutes to starters who produce less. So the row with weight 0 is the harder test, and there the plan shows no clear difference. **A coach who picks good starters and plays them for 36 minutes does as well as our plan.** The plan does it inside the limits, with a legal lineup in each block.

### The weight of the forecast

The plan was made with the predicted rates, so the 10 extra minutes help it a little. We tested other weights against the coach, with the same players:

| Extra minutes | Plan minus the coach |
|---|---|
| 0 | +3.9 (1.7 to 6.4) |
| 10 (used) | +5.0 (3.4 to 6.8) |
| 30 | +5.5 (4.1 to 7.2) |

The plan is ahead with each weight, also with 0, where the forecast has no part in the measure.

### Only the close games

A result this good needs a second look. When a game is decided early, the coach rests his best players, and our plan does not. So we split 270 games of 2025-26 by their final margin (`python src/study_close_games.py`, saved in `backend/evidence/close_games.json`):

| Final margin | Games | Plan minus the coach |
|---|---|---|
| 5 points or less | 51 | +3.3 (1.2 to 5.4) |
| 6 to 14 points | 118 | +4.5 (3.4 to 5.5) |
| 15 points or more | 101 | +10.2 (8.7 to 11.9) |
| All | 270 | +6.4 (5.5 to 7.4) |

- **The large number comes from games with no tension.** The fair one is +3.3, in the close games. The Trust page shows it first.
- **Without the forecast in the measure,** the gain in close games is +2.4, and its interval holds 0 (-0.1 to 4.9). So this gain is not proven.
- **A part of the gain can be fatigue that the test does not see.** In close games, the 5 usual best players get 144 minutes from the plan and 137 from the coach.

**Does it hold in other seasons?** Yes. We planned 4 games of each team in each season from 2021-22 to 2024-25, with models that saw only the seasons before (`python src/study_seasons.py`, saved in `backend/evidence/seasons.json`):

| Season | Plan minus the coach | Plan minus equal minutes |
|---|---|---|
| 2021-22 | +4.1 (2.8 to 5.5) | +7.6 (6.3 to 8.8) |
| 2022-23 | +3.8 (2.4 to 5.4) | +6.8 (5.4 to 8.2) |
| 2023-24 | +3.8 (2.6 to 5.0) | +8.4 (7.0 to 9.9) |
| 2024-25 | +3.7 (2.4 to 5.1) | +7.6 (6.2 to 9.1) |

We chose the settings of the plan on these seasons, so this is a check and not a clean test. It also holds games that were decided early.

So we say: the plan gives more minutes to the players who produce more, and this looks better on paper. We do not say that it wins more games.

This is a what-if, not a proof. It assumes that a player keeps his production per minute when his minutes change. The coach also chose the real minutes for reasons that the data does not hold, such as defence.

## The algorithms

| Test | Result |
|---|---|
| GA against the exact best plan, 116 plans | the same plan in 112. The worst one is 0.33% below |
| Substitution MDP over a fixed order | +0.06% (0.04 to 0.08) |
| Substitution MDP over the best lineup of each block | +0.69% (0.65 to 0.73) |
| Chance of 3 wins in 5 games, 20 plans | MDP 58.09%, fixed plans 57.65% and 57.57% |

- **The exact best plan** comes from dynamic programming over the players (`exact_plan.py`). It is only a yardstick. The app plans with the GA. The next section tests other rotation sizes.
- **The local search** of the GA comes from this test. Without it, the first GA was 4.1% below the best plan on average and 15.9% at worst. We chose the settings on 20 of the 60 games and checked them on the other 40.
- **The MDP (Markov decision process) values** are expected values inside the model. They are exact, because no lineup changes the game context. They are not real results. The gain over a fixed order is close to 0, for 2 reasons. Only 9% of the states have 2 or more lineups. And the reward pays for the usual order, because we want an order that looks like the one of a coach. Without that bonus the gain is +0.24%. So this step gives the coach a realistic order, and not more production.

## Genetic algorithm or CP-SAT

CP-SAT is the constraint solver of Google OR-Tools. The scripts use it, and the app uses the genetic algorithm (GA). We gave both of them the same 300 plan problems: 60 games of the validation season 2024-25, each with 5 sizes of the limits.

| Most players | Most minutes of a player | Plans | GA not the best | Worst gap of the GA | Median time, CP-SAT | Median time, GA |
|---|---|---|---|---|---|---|
| 7 | 36 | 51 | 0 | 0.00% | 0.02 s | 0.38 s |
| 8 | 36 | 60 | 0 | 0.00% | 0.02 s | 0.34 s |
| 10 | 28 | 52 | 0 | 0.00% | 0.01 s | 0.33 s |
| 10 | 36 | 60 | 1 | 0.10% | 0.02 s | 0.33 s |
| 12 | 36 | 60 | 2 | 0.11% | 0.02 s | 0.33 s |

- **CP-SAT is the better solver for this problem.** It proves the best plan every time, in 0.02 seconds. The GA needs 0.34 seconds and finds the same value in 280 of 283 plans. Its gap is 0.001% on average and 0.11% at worst.
- **17 problems have no plan.** CP-SAT proves it, and the GA only finds none. These are nights with many players out.
- **Why the app keeps the GA.** The plans are the same in practice, and the coach cannot see a gap of 0.1%. The GA needs no solver library, and it shows its search in the app. It also accepts any score, and CP-SAT needs whole numbers and linear terms.
- **This test made the GA better.** With 1 run of 100 generations, it missed the best plan in 25 of 299 plans of an earlier test, by 15.3% at worst. So the app uses 3 runs of 34 generations.

To run it again:

```bash
cd backend && uv run python src/study_plans.py --problems problems.json
cd .. && .venv/bin/python scripts/compare_solvers.py backend/problems.json reports/solvers_new
```

The results are in [reports/solvers_player_value](../reports/solvers_player_value/metrics.json). The ones of the plan score before 31 December are in [reports/solvers](../reports/solvers/metrics.json).

**Is the genetic algorithm needed at all?** Read [SEARCH_METHODS.md](SEARCH_METHODS.md). It compares 8 search methods, switches off each part of the GA, and tests a plan where the value is not a sum over the players.

## The settings on the validation season

The saved models learned from 2024-25, so `src/study_plans.py` fits its own models on the seasons before it. It plans 110 games of 2024-25, 4 for each team less the games with a player who has no forecast. The plan chooses from the players who played. The results are in `backend/evidence/plan_settings.json`.

| Setting | Value | Plan minus the coach | Change against the used value | Starters in common with the coach, of 5 | Minutes apart, mean for each player |
|---|---|---|---|---|---|
| Weight of the starting-five coefficient | 0 | +4.5 (2.8 to 6.1) | +0.1 (0.0 to 0.2) | 3.99 | 6.4 |
| Weight of the starting-five coefficient | 0.5 | +4.4 (2.7 to 6.0) | 0.0 (-0.1 to 0.1) | 3.90 | 6.4 |
| Weight of the starting-five coefficient | 1 (used) | +4.4 (2.7 to 5.9) | - | 3.82 | 6.4 |
| Weight of the starting-five coefficient | 2 | +4.4 (2.8 to 5.9) | 0.0 (-0.1 to 0.1) | 3.72 | 6.4 |
| Cost of changing the usual minutes | 0.0125 | +6.9 (4.8 to 9.0) | +2.6 (1.8 to 3.3) | 3.76 | 8.7 |
| Cost of changing the usual minutes | 0.025 | +6.0 (4.1 to 7.8) | +1.6 (1.1 to 2.1) | 3.83 | 7.7 |
| Cost of changing the usual minutes | 0.05 (used) | +4.4 (2.7 to 5.9) | - | 3.82 | 6.4 |
| Cost of changing the usual minutes | 0.1 | +2.5 (1.0 to 3.9) | -1.9 (-2.3 to -1.5) | 3.83 | 5.5 |
| Bonus of a starter | 0 | +4.3 (2.7 to 5.9) | 0.0 (-0.2 to 0.1) | 3.65 | 6.4 |
| Bonus of a starter | 0.05 (used) | +4.4 (2.7 to 5.9) | - | 3.82 | 6.4 |
| Bonus of a starter | 0.1 | +4.4 (2.8 to 6.0) | +0.1 (0.0 to 0.1) | 3.93 | 6.4 |

- **The starting-five coefficient changes who starts and not the production.** So we keep the weight of 1 that the report defines. The plan agrees with the coach a little less with it: 3.82 starters of 5, against 3.99 without it.
- **A lower cost of changing the minutes gives more production in this test.** The test counts a player as equally good in each minute, so it cannot see that he gets tired. We keep the cost and say so.
- **The plan is ahead of the coach by 4.4 (2.7 to 5.9).** The test season gives nearly the same number, 5.2. Read [the close games](#only-the-close-games) for what it means.

**Is the rotation realistic?** The table compares the shape of the plans with the real rotations of the same games:

| | Plan | Coach |
|---|---|---|
| Players who play | 9.6 | 10.7 |
| Most minutes of a player | 34.9 | 36.2 |
| Minutes of the 5 players who play most | 155 | 158 |
| Games with all 5 starters at 36 minutes or more | 0% | 0% |
| Games where a substitute plays more than a starter | 85% | 65% |

The plan uses 1 player less than the coach, and it gives a substitute more minutes than a starter in more games. A coach does this too, but less often.

## The players who are absent without a report

*An earlier step. The model of [AVAILABILITY.md](AVAILABILITY.md) now decides who plays, and it beats this rule. The rule stays for a player with no chance.*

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
| MDP | 207.26 | 0.00% | 0.00% | - |
| Fixed order | 207.13 | 0.06% | 0.37% | 0.13 (0.13 to 0.14) |
| Genetic algorithm | 207.12 | 0.07% | 0.28% | 0.14 (0.14 to 0.14) |
| Best lineup of each block | 205.86 | 0.68% | 1.09% | 1.40 (1.38 to 1.42) |

- **The simulation agrees with the exact values.** Each path is a random series of game contexts, with the seed 10042. All the policies get the same paths. The 95% interval holds only the error of the simulation. It says nothing about real games.
- **The differences are small.** A game has about 6,300 states. Only 9% of them have 2 or more lineups, because the plan already fixes the minutes. In 2 of the 60 games, a fixed order is as good as the MDP.
- **The values hold the order bonus.** So do not compare them with the values of another bonus or cost.
- **The MDP is the best one by design.** It solves the model exactly, so no policy can pass it. This test shows how much the other policies lose.

**The genetic algorithm of this test.** A chromosome has 1 gene for each state, and the gene is a legal lineup. The fitness is the exact expected value of the whole policy. The population has 40 policies and runs for 40 generations. It uses tournaments of 3, uniform crossover, a mutation rate of 0.1 and 2 elites. One run is 0.11% below the MDP on average. The app does not use this algorithm. It plans the minutes with another genetic algorithm.

**Other settings.** The table shows how far each policy is below the MDP:

| Chance that the context stays | Fatigue | Genetic algorithm | Fixed order | Best lineup of each block |
|---|---|---|---|---|
| 0.3 | 0 | 0.10% | 0.17% | 0.71% |
| 0.3 | 0.08 | 0.08% | 0.09% | 0.71% |
| 0.3 | 0.16 | 0.08% | 0.46% | 1.08% |
| 0.6 | 0 | 0.09% | 0.14% | 0.68% |
| 0.6 (used) | 0.08 (used) | 0.07% | 0.06% | 0.68% |
| 0.6 | 0.16 | 0.06% | 0.38% | 1.00% |
| 0.8 | 0 | 0.09% | 0.13% | 0.62% |
| 0.8 | 0.08 | 0.07% | 0.05% | 0.62% |
| 0.8 | 0.16 | 0.05% | 0.34% | 0.93% |

With the fatigue that we use, or less, the fixed order loses 0.17% or less. With twice the fatigue it loses 0.3% to 0.5%. The best lineup of each block always loses the most, because it does not see that a player gets tired later.

## The settings that people chose by hand

Some settings have no true value in the data, such as the cost of a substitution. We change 1 setting at a time and plan 30 of the games again, with the players who played.

| Setting | Used | Tried | Mean minutes that move, of 240 | Mean starters that change, of 5 | Production |
|---|---|---|---|---|---|
| Weight of a rebound | 1.2 | 0.6 | 1.3 | 0.0 | -0.1 (-0.4 to 0.2) |
| Weight of a rebound | 1.2 | 2.4 | 2.4 | 0.1 | +0.4 (0.1 to 0.6) |
| Weight of an assist | 1.5 | 0.75 | 1.2 | 0.1 | +0.2 (0.1 to 0.4) |
| Weight of an assist | 1.5 | 3 | 2.1 | 0.2 | +0.2 (-0.1 to 0.4) |
| Fit in another position | 0.8 | 0.6 | 0.5 | 0.1 | +0.1 (0.0 to 0.3) |
| Fit in another position | 0.8 | 1 | 1.6 | 0.8 | +0.2 (0.0 to 0.6) |
| Bonus of a starter | 0.05 | 0 | 0.7 | 0.3 | 0.0 (-0.1 to 0.0) |
| Bonus of a starter | 0.05 | 0.1 | 0.0 | 0.2 | 0.0 (0.0 to 0.0) |
| Cost of changing the usual minutes | 0.05 | 0.025 | 8.0 | 0.2 | +1.4 (0.5 to 2.4) |
| Cost of changing the usual minutes | 0.05 | 0.1 | 9.5 | 0.1 | -2.0 (-3.2 to -0.8) |

- **The plan is stable.** On average, no change moves more than 10 of the 240 minutes.
- **The starter bonus does little.** Without it, 0.3 of the 5 starters change on average. The starting-five coefficients now do most of the work of choosing the starters.
- **The settings are not tuned to this test.** A lower cost of changing the minutes and a higher weight of a rebound give a little more production here. The test does not see tired players, and a search on the test games would adjust the settings to these games. So we keep the values.

The substitution MDP is never behind the simple orders, whatever the value. With a larger bonus it is nearly the same as a fixed order:

| Setting | Used | Tried | Over a fixed order | Over the best lineup of each block |
|---|---|---|---|---|
| Chance that the game context stays | 0.6 | 0.333 | +0.09% | +0.80% |
| Chance that the game context stays | 0.6 | 0.9 | +0.04% | +0.64% |
| Cost of a substitution | 0.5 | 0.25 | +0.12% | +0.72% |
| Cost of a substitution | 0.5 | 1 | +0.19% | +0.86% |
| Fatigue of each block in a row | 0.08 | 0 | +0.12% | +0.75% |
| Fatigue of each block in a row | 0.08 | 0.16 | +0.42% | +1.09% |
| Bonus of the usual order | 0.05 | 0 | +0.24% | +0.56% |
| Bonus of the usual order | 0.05 | 0.1 | +0.02% | +1.07% |

## How much a decision can change

`src/study_decisions.py` asks what each decision can gain at most. It uses the same 60 games of 2025-26 and chooses no setting. The results are in `backend/evidence/decision_study.json`.

**The win chance.** The table holds the change in percentage points, over 60 games:

| Change | Mean | Lowest | Highest |
|---|---|---|---|
| Our plan instead of the usual rotation | +1.9 | -5.3 | +8.3 |
| Our plan instead of equal minutes for the same players | +4.2 | +0.5 | +8.8 |
| The best player is out, and we plan again | -5.7 | -17.0 | -0.7 |

**These are values of the model, and not a proof.** The win model gives each player a value in points of margin, and the plan moves minutes to the better players. The model learned these values from real games, but it cannot prove that a change of minutes causes a win. In 360 games of 2022-23 to 2024-25, the real plus-minus of the planned minutes is 0.34 points better than without this value, and the interval holds 0 (-0.19 to 0.93).

**The version before the value of the players gave +0.1 and +0.5.** That win model looked at the production of the rotation, and it gave the minutes nearly no weight. So the page then said that a plan changes nothing. Read [the value of a player](MODELS.md#the-value-of-a-player).

**The highest and the lowest are far apart.** A plan is below the usual rotation when it gives the minutes to players who produce more but are worth less. The search now counts both ([why](GAME_PLAN.md#the-plan-and-the-win-chance-agree)).

**The substitutions, with more freedom.** The plan fixes the minutes, so the order has few choices left. We gave it more: a rotation of 7 players, and blocks of 2 minutes instead of 4. The table shows 16 games. In the other 4, no plan has 7 players.

| Blocks | States of a game | States with a choice | MDP over a fixed order | MDP over the best lineup of each block |
|---|---|---|---|---|
| 4 minutes | 532 | 20% | +0.06% | +0.53% |
| 2 minutes | 139,415 | 42% | +0.98% | +0.71% |

More freedom raises the gain: with blocks of 2 minutes, the MDP is 0.98% above a fixed order on average and 1.4% at most. The states grow by 262 times. With 10 players and blocks of 2 minutes, the largest quarter has more than 6 million states, in each of 10 plans that we counted. **This is why the plan fixes the minutes before the order.** The minutes carry most of the value, and 1 problem for both would be too large.

**The score.** The order of the app does not see the score. We added it to the last quarter of the 60 games. The new MDP maximizes the win chance, and its state holds the margin. The margin moves by chance with a spread of 5.0 points in each 4 minutes and keeps 97% of its value, as in 7,053 games from 2019-20 to 2024-25.

| Margin after 3 quarters | Best order for the score | Best order for the production | Usual order | Worst order |
|---|---|---|---|---|
| -10 | 14.52% | 14.48% | 14.46% | 14.29% |
| -5 | 30.28% | 30.21% | 30.20% | 29.94% |
| 0 | 50.99% | 50.90% | 50.89% | 50.59% |
| +5 | 71.44% | 71.35% | 71.35% | 71.08% |
| +10 | 86.60% | 86.53% | 86.54% | 86.36% |

These orders have no bonus for the usual order. Against the usual order, the score adds at most 0.27 points in any game, so we leave it out. The reason is simple: with fixed minutes, each lineup plays anyway, and only the order changes. The score matters more when the coach changes the minutes. Real coaches do: starters play 31.7 minutes on average in games that end within 5 points, and 26.7 in games that end with 21 or more. The app does not plan this change.

**The next games.** The goal is 3 wins in the next 5 games. "Same effort" gives each game the same share of the budget.

| Case | Windows | MDP | Same effort | Nearest game first | Most effort first |
|---|---|---|---|---|---|
| Rules of the app | 60 | 51.64% | 51.49% | 51.10% | 51.03% |
| Only the windows with a back-to-back | 42 | 48.97% | 48.84% | 48.39% | 48.39% |
| Best player out | 55 | 49.81% | 49.63% | 49.22% | 49.10% |
| 1 more effort of 24 minutes | 60 | 51.66% | 51.49% | 50.88% | 50.73% |
| Tighter budget: 30 for each game, 60 in a back-to-back | 43 | 51.38% | 49.67% | 50.97% | 50.89% |

Some windows are not in the table: with few players, no effort has a plan in every game. This leaves out 5 windows with the best player out and 17 with the tighter budget.

- **An effort now moves the win chance.** From `light` to `push`, the chance of a game moves by 4.1 points on average. It was 0.3 before the value of the players.
- **But the choice of the game still adds little.** The MDP is never worse, and it adds 0.15 points over the same effort. The windows are close to each other in difficulty, so most orders are about as good.
- **It adds more when the limits are tight:** 1.7 points on average, and 4.1 at most.

**Tired players from game to game.** The plan does not make a player worse after a hard game. We checked this on 70,661 player games from 2019-20 to 2024-25: after 10 minutes more than usual, the production per minute of the next game changes by -0.11% (-0.61 to 0.40). On back-to-backs it changes by -0.46% (-1.80 to 0.83), with 11,222 player games. Both intervals hold 0. Coaches already rest tired players, so this does not prove that load has no effect.

To measure the tired players, the moves of the margin and the minutes of the starters again, run `python scripts/study_game_data.py reports/game_data_new` from the repository root. The results are in [reports/game_data](../reports/game_data/metrics.json).

## The rest nights and plan B

`python src/study_rest.py` (from `backend/`) runs this test and saves `backend/evidence/rest_nights.json`. It chooses no setting of the app. The first 2 parts use the 60 games of 2025-26 of the other tests. Each interval holds 95%, from random draws of game days.

**Rest nights.** The 2 players with the most predicted minutes each miss 1 of the next 5 games. The best nights give 0.43 points more chance of the goal than the back-to-back, 0.47 more than random nights and 0.90 more than the worst nights. A night of the top player costs 5.00 points of win chance (4.33 to 5.66). In 3 of the 60 games, too few players were left for a plan, so 57 count. [NEXT_GAMES.md](NEXT_GAMES.md#rest-nights) has the table. The win model scores its own choice here, so the gain cannot be below 0. The result is that it is small.

**Plan B against a simple repair.** In each game we take out each of the 3 players with the most planned minutes, 180 absences in all. One answer is a new plan. The other keeps the plan and shares his minutes in proportion, inside the limits. Both use only players who really played, and we value them with the real production per minute. The 2 answers show no clear difference: the new plan gives 0.27 less production a game (-0.59 to 0.11), and it is better in 45% of the absences. The repair may use fractions of a minute and does not check the positions, which helps it a little.

**The price of an absence.** We take the first game that the best player of a team misses, with his name on the injury report. The model of each season saw only earlier seasons. It predicts the margin with him and without him, and we compare the drop with the real one.

| Seasons | Games | Predicted drop, old model | Predicted drop | Real drop | Gap left |
|---|---|---|---|---|---|
| 2021-22 to 2024-25 | 250 | 0.90 | 1.95 | 3.51 (2.02 to 5.14) | 1.56 (0.08 to 3.14) |
| 2025-26 | 98 | 0.90 | 1.90 | 4.52 (1.75 to 7.44) | 2.62 (-0.21 to 5.69) |
| 2021-22 to 2024-25, no other regular out | 152 | 0.84 | 1.77 | 2.56 (0.58 to 4.66) | 0.79 (-1.13 to 2.93) |
| 2025-26, no other regular out | 60 | 0.90 | 1.80 | 4.67 (1.11 to 8.58) | 2.88 (-0.65 to 6.77) |

All the drops are in points of margin. The real drop is the prediction with him minus the real margin, so it moves a little with the model. A regular played 20 minutes or more in the game before. The old model had no input for the players who are out.

- **The model counts about twice as much as the old one for a missing star.**
- **The price is still too low.** In the 250 games of the earlier seasons, the model says 1.95 points and the teams lost 3.51. The interval of this gap does not hold 0. The other rows point the same way, and their intervals hold 0. The costs of the rest nights and of plan B can be low for the same reason.

A factor of 1.80 on the drop fits the first seasons. On 2025-26 it lowers the error of the margin only from 11.52 to 11.49 points, and the interval of the change holds 0 (-0.45 to 0.37). So the app does not use the factor.

## The ranges

The 80% range of the player model holds 79.7% to 80.9% of the real results of 2025-26, for each of the 4 targets. On the first games of 2026-27 it holds 78.7% to 82.4%.

## The final wins

For each season, we train the game model on earlier seasons only. From 3 dates, we predict the wins of the 30 teams and count the teams inside their 90% range.

| From | 2023-24 | 2024-25 | 2025-26 |
|---|---|---|---|
| Game 1 | 53% → 87% | 53% → 77% | 53% → 73% |
| Game 31 | 73% → 93% | 67% → 87% | 67% → 93% |
| Game 56 | 87% → 93% | 83% → 90% | 73% → 87% |

The first number counts the games as independent. The second one adds 1 strength shift for each team and season. We chose its spread, 3 points of margin, on 2023-24: of 9 values from 0 to 8, it has the lowest mean CRPS (continuous ranked probability score) over the 3 dates. The error of the model already holds this spread, so we take it out of the luck of each game. The win chances and the expected wins do not change. We saw the 3 seasons in the same run, so the later seasons are a check and not a blind test.

At game 1 the ranges are still too narrow, and the expected wins are off by 8 to 9. The model does not know the trades and signings of the summer. With 30 teams, each share has a standard error of about 3 to 9 points.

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
| `study_close_games.py` | The plan against the coach, split by the final margin |
| `study_plans.py` | The script that tests the settings on the validation season |
| `study_decisions.py` | The script that measures how much a decision can change |
| `study_rest.py`, `ai/evaluation/rest_study.py` | The rest nights, plan B against a simple repair, and the price of an absence |
| `ai/evaluation/score_order.py` | The order of the last quarter with the score in the state |
| `ai/evaluation/what_ifs.py` | The order with more freedom, the next games under other rules and the effect of a plan on the win chance |
| `ai/evaluation/range_coverage.py` | The coverage of the 80% ranges |
| `ai/evaluation/season_backtest.py`, `season_spread.py` | The final wins of past seasons |
