# Plan one game

This guide says how the app plans a game: which metric each step uses, which method makes it, and which route serves it. The backend owns every rule on this page. The ML service and the decisions service only see numbers and names.

## The chain

| Step | Metric | Method |
|---|---|---|
| 1. Predict each player | Points, rebounds, assists and minutes in the game | Ridge regression in 2 steps: the minutes, then the statistics (`player_performance`) |
| 2. Rate each player | Value per minute | Formula |
| 3. Choose the starters and the minutes | Plan score | Genetic algorithm |
| 4. Predict the game | Home margin, then win chance | Linear regression (`game_result`) |
| 5. Order the substitutions | Value of the 5 players in each block | Markov decision process (MDP) |

## The metrics

- **Production** = points + 1.2 x rebounds + 1.5 x assists. The 3 numbers are `rotation.weights` in `config.yaml`.
- **Value per minute** = predicted production / predicted minutes. A player with too few games this season for the model uses the averages of his last 10 games.
- **Coach priorities** change the production that the plan looks for. Each of the 3 weights (they add up to 1) multiplies its stat by 3 x weight, so equal weights give the standard production. The priorities are choices of the coach, not an algorithm.
- **Plan score** = for each player, value per minute x minutes x position fit, minus `minutes_change_cost` x (minutes - predicted minutes)^2. The score also gains `margin_weight` (32) for each point of margin that the plan adds over the usual minutes of the same players (`margin_edge`). So the score of a weak team is not lower, and the scores of 2 teams have the same scale. Read [why](#the-plan-and-the-win-chance-agree). The cost keeps the plan near the usual role of each player. A player who can play and stays on the bench has a cost too, for the minutes he loses. A player who is out has none. The position fit is 1 in the position of the player and 0.8 in another starting slot. Each starter adds `starter_bonus` (0.05) x his predicted production, so the best players start. We tested it on 60 real games of 2025-26, with the injury report of the day before: the best available player starts in all the plans, and in 67% without the bonus. The plan and the real coach share 3.6 of 5 starters, and 3.1 without it.
- **Starting-five coefficient** = the points of margin that a player adds to a starting five, from a model of the ML part. Each starter adds `lineup_weight` (1) x his coefficient to the plan score. A player whom the model does not know counts 0, and the Rotation tab marks him. `LineupService` in `ai/prediction/` reads the coefficients from the `starting_fives` model, and uses only versions fitted on seasons before the game. The trades do not use it. The win chance does not use the coefficient.
- **Team production** = the standard production of a team in 240 minutes. For a plan, it is the sum of value per minute x minutes.
- **Usual rotation** = the 10 available players with the most recent minutes, with their minutes scaled to add up to 240.

## The win chance

The model reads 4 inputs, each as home team minus away team or for 1 side:

- `diff_lineup_value`: the value of the players who can play, in points of margin. Read [how a player gets his value](MODELS.md#the-value-of-a-player).
- `diff_opponent_adjusted_margin`: the results of this season, corrected for the opponents.
- `home_back_to_back` and `away_back_to_back`: did the team play the day before?

The model counts on the same players as the planner. Read [who can play](AVAILABILITY.md). It uses only what is known before the game.

A plan moves the predicted margin:

```
margin with the plan = margin + coefficient of diff_lineup_value x (value of the plan - value of the usual rotation)
```

The value of a plan is the mean value of its players, weighted by their minutes. So an absence, a change of minutes and a player who comes back all have 1 price.

**The first game of a season.** The last games of a team are from before the summer. So the app takes the names from the list of players of that first game and from its injury report. It reads no minutes and no result of that game. A player who was left out with no report is not on the list.

**The 2 plan pages of a game add up to more than 100%.** The win chance with the usual minutes always adds up to 100%. But each page adds what its own plan gains, and it assumes that the opponent keeps its usual minutes. In 29 random Boston games of 2025-26, after the first 20 games, the 2 pages add up to 104.9% on average (99.5% to 110.8%). So use the number of a page to compare your own plans. The gain of a plan is a value of the model, and [the tests](DECISION_EVALUATION.md#how-much-a-decision-can-change) do not prove it.

The win chance is the chance that a normal margin, with the spread of the validation errors, is above 0. It uses the value of the players and not the priorities of the coach, so the priorities cannot raise it by themselves.

## The plan and the win chance agree

**The problem.** The plan looked only for production. The win chance uses the value of the players. So the 2 could disagree: 1 recommended plan in 5 was more than 0.5 points of value worse than the usual rotation. For a game of Denver, the app recommended a plan that lowered its own win chance.

**The options.** We could explain the difference on the page. We could plan on the value alone, but then the priorities of the coach would stop working. We chose to add the value to the plan score, with a weight.

**The rule, written before the test.** Take the smallest weight that leaves at most 1 plan in 10 clearly worse than the usual rotation, with no proven loss of real production.

**The test.** We planned 360 games of 2022-23 to 2024-25, with the players of the day before. Production and plus-minus use what the players really did in the game, against weight 0:

| `margin_weight` | Plans clearly worse | Real production (95% interval) | Real plus-minus (95% interval) |
|---|---|---|---|
| 0, the plan before | 19.7% | - | - |
| 4 | 16.9% | 0.8 (0.6 to 1.0) | 0.08 (-0.08 to 0.24) |
| 8 | 15.6% | 1.6 (1.4 to 1.9) | 0.34 (0.10 to 0.60) |
| 16 | 11.9% | 2.7 (2.3 to 3.1) | 0.30 (-0.08 to 0.71) |
| **32, used** | **9.2%** | 4.0 (3.5 to 4.6) | 0.34 (-0.19 to 0.93) |

- **The season after says the same.** In 120 games of 2025-26, the plans that are clearly worse go from 17.5% to 5.8%, and the real production grows by 3.9 (2.9 to 4.9).
- **A plan can still lower the win chance, mostly when few players are left.** We looked at 150 games of 2025-26. In 11 of them the plan is more than 2 points of win chance below the usual minutes, and in 9 of those only 8 players are left. The worst one is the last game of Minnesota, 11.3 points below: only 6 players are sure to play. The usual minutes are stretched to fill 240, so a starter can get more than 48 minutes, which is impossible. The plan stops at 36. So the plan shows the real chance there, and the chance with the usual minutes is too high.
- **The plan is compared with the players of the win model.** With a short squad, the app [calls up more players](AVAILABILITY.md). The win model does not count them, so the usual minutes do not count them either. A test checks this rule.
- **The plan goes further from the coach.** The minutes of a player differ from the real ones by 8.3 minutes, and by 7.3 with weight 0.
- **Some plans still lose.** They come from nights with 4 or more players out. The usual rotation then asks the stars for more than 36 minutes, and the plan does not allow that.
- **We stopped at 32.** We tried no larger weight, because the rule asks for the smallest one.
- **The table is from the morning of 31 December.** With the player models of the afternoon, weight 32 leaves 10.6% of the plans clearly worse, just above the limit of the rule, and the gain in production is 3.4 (2.9 to 3.9). We kept 32. `backend/evidence/plan_value.json` holds the new test.

Run the study with `python src/study_plan_value.py` from `backend/`. It takes about 10 minutes and saves `backend/evidence/plan_value.json`.

## How the genetic algorithm plans

The genetic algorithm (GA) chooses 1 option for each player.

- **Gene:** the option of a player. He sits on the bench, plays `m` minutes, or starts as a guard, a forward or the center and plays `m` minutes. The minutes go in steps of 4.
- **Chromosome:** 1 gene for each player.
- **Limits:** 240 minutes in total, 5 to 10 players (the coach can change the 10), and a starting five with 2 guards, 2 forwards and 1 center. A player in the rotation plays 8 to 36 minutes. A starter plays at least 20.
- **Fitness:** the plan score, minus a penalty that grows with the distance outside the limits.
- **Operators:** tournaments of 3, uniform crossover, a mutation chance of 0.05 for each gene, and the 2 best plans go on. It runs 3 times, for 34 generations of 200 plans each, with seed 42.
- **Local search:** at the end of each run, the best change of 1 or 2 players, again and again until no change helps. An exact total of 240 minutes needs 2 changes that balance each other, and mutation seldom finds them.

Read [DECISIONS_SERVICE.md](DECISIONS_SERVICE.md) for the contract, and [DECISION_EVALUATION.md](DECISION_EVALUATION.md) for the distance to the exact best plan.

## The priorities of the coach

The coach picks a fixed profile or compares the 3 stats in pairs. The analytic hierarchy process (AHP) turns the pairs into weights:

1. The coach says how many times 1 stat is as important as another, from 1 to 9. The 3 answers fill a 3 x 3 matrix, with the inverse value on the other side of the diagonal.
2. The weights are the geometric means of the rows, divided by their sum.
3. The consistency ratio measures how much the answers contradict each other. The app rejects a ratio of 0.1 or more and keeps the last accepted weights.

These weights change the plan only a little. The view **What matters tonight** of the Strategy tab compares whole plans instead. Read [GOALS.md](GOALS.md).

New priorities do not change the plan by themselves. The Strategy tab says that the minutes and the win chance are out of date, and **Update the plan** makes a new plan.

## Who plays

- A player listed `Out` does not play. For every other player, a model gives his chance to play tonight. The plan counts on him from a chance of 60%. Read [AVAILABILITY.md](AVAILABILITY.md).
- The win chance counts on the same players as the plan. So an absence never costs a team twice.
- A player with no chance follows the older rule: `Doubtful`, or 2 missed games with no report, means that he does not play. This happens in a trade.
- A lock of the coach wins over this rule: `in` means that the player can play.
- **A player who just joined.** The list holds the players whose last game was for the team, so it misses a player in his first game after a trade. A lock `in` or `starter` on a player of another team adds him. He needs 1 game this season. The Rotation tab has the button **Add a player who just joined**. The win model does not know him, so his production is a gain of the plan. He has the field `joined`.
- A lock of the coach wins: `starter` puts the player in the starting five, `out` leaves him out.
- A player plays at most 36 minutes, or 32 when he played the day before.
- `caps` gives the most minutes of a player. The plan of the next games uses it.

## Plan B

What if a player cannot play tonight? The Rotation tab has the answer ready. For each of the 8 players with the most minutes, the app locks him out and plans the game again. It shows the new win chance, the points lost, who takes his minutes and who starts now. The list starts with the player whom the team misses most. The button **Out** puts the lock in the plan of the coach.

The cost is the win chance of the plan minus the one of plan B. It can be below 0 for a player with a low value per minute, and then the app says "no loss".

A new plan shows no clear difference from a simple repair, which shares his minutes among the other players in proportion. With the real production of 180 absences, the difference is 0.27 a game (0.59 less to 0.11 more). The use of plan B is the ready answer: a plan inside every limit, the new starter and the points lost. Read [the test](DECISION_EVALUATION.md#the-rest-nights-and-plan-b).

## The substitution order

The minutes of the plan never change here. The order has 2 steps.

**1. The usual order.** A timeline spreads the minutes over the 12 blocks of 4 minutes, as real coaches do. `starter_pattern` in `config.yaml` holds the mean number of starters on court in each block of the close games of 2019-20 to 2023-24:

| Block | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Starters on court | 5.0 | 4.2 | 1.5 | 1.7 | 3.3 | 3.9 | 4.9 | 4.0 | 1.7 | 1.9 | 3.4 | 4.0 |

- The starters play the first block. The 5 players with the most minutes play the last one.
- Each block between takes the players who need it most: the share of their blocks left that belongs to this block in the pattern.
- At least 1 starter stays on court, while the starters have minutes left. He takes the place of the last substitute who can wait.
- After 3 blocks in a row a player rests, unless he must play to spend his minutes. Half-time rests everybody.

**2. The reaction to the game.** 1 MDP for each quarter picks the 5 players of each block. It moves away from the usual order when the game context makes it worth it.

- **State:** the block, the blocks left for each player in the quarter, the blocks in a row that each player comes with, and the game context (balanced, need passing, need rebounds).
- **Action:** a lineup that still lets every player spend his blocks. The first lineup of the game is the starting five.
- **Reward:** the value of the 5 players, minus `substitution_cost` (0.5) for each player who comes on, plus `order_bonus` (0.05) for each player who keeps the block that he has in the usual order:

  ```
  value of a player = (value per minute + bonus) x 4 minutes x max(0, 1 - fatigue x blocks in a row before)
  ```

  The bonus is 0 in the balanced context, 0.4 x his predicted assists per minute when the team needs passing, and 0.4 x his predicted rebounds per minute when it needs rebounds. `fatigue` is 0.08. A block on the bench rests a player, and so does the break between quarters. After a break, a change costs nothing.
- **Next state:** the context stays the same with chance 0.6, or changes to one of the other 2.

The backend builds the states and sends them to `POST /mdp`. The settings are in `substitutions` of `config.yaml`. We chose the cost and the bonus on real lineups ([DECISION_EVALUATION.md](DECISION_EVALUATION.md)). The fatigue, the context bonus and the chances of the context are assumptions.

**What the order does not promise.** Each quarter is a problem of its own. So a player can end a quarter with 1 run and start the next one with another: in 20 real games, every order had a player with 5 or 6 blocks in a row across a break. The position rule (2 guards, 2 forwards, 1 center) holds only for the starting five. In the same games, 50% of the blocks kept it.

## Routes

The JSON types are in `frontend/src/api/`. All the paths start with `/season/{team_id}/games/{game_id}`.

| Route | Request | Answer |
|---|---|---|
| `GET /players` | | `GamePlayers` |
| `GET /game-read` | | `GameRead` |
| `POST /plan` | `PlanRequest` | `PlanResult` |
| `POST /plan/win-chance` | `PlanRequest` | `PlanScore` |
| `POST /plan/checks` | `PlanRequest` | `PlanChecks` |
| `POST /plan/absences` | `PlanRequest` | `AbsencePlans` |
| `POST /substitutions` | `PlanRequest` | `SubstitutionsResult` |

`GET /priorities/profiles` gives the fixed priorities. `POST /priorities/ahp` turns pair comparisons of the coach into weights.

```
PlanRequest   { locks: {player_id: "starter" | "out" | "in"}, profile: name | {points, rebounds, assists}, max_rotation: number, caps: {player_id: minutes} }
PlanResult    { lock_error, model_versions, players: PlanPlayer[], plan: GamePlan | null, limits: PlanLimits, rule_plans: {name, objective}[] }
PlanPlayer    { player_id, name, position, production, availability, predicted_minutes, value_per_minute, tired, can_start, lineup_coefficient: number | null, margin_value, margin_edge }
GamePlan      { starters: {player_id, slot}[], minutes: {player_id, minutes}[], objective, feasible, seconds, history }
PlanScore     { request, result: PlanResult, production_change, margin_change, win_probability: number | null }
PlanChecks    { runs: {mean, spread, feasible_share} }
AbsencePlans  { win_chance: number | null, plans: {player_id, minutes, win_chance, cost, gains: {player_id, minutes}[], new_starters: player_id[]}[] }
GameRead      { game_id, win, availability, team_line, reasons, pairs, priorities, options: {name, score: PlanScore}[], smallest_rotation }
SubstitutionsResult { lock_error, error, block_minutes, blocks, contexts, paths, expected_value, states, seconds }
```

- Every field of `PlanRequest` has a default: no locks, `balanced`, 10 players, no caps. `max_rotation` goes from 5 to 12.
- `minutes` of a plan lists only the players who play.
- `objective` is the plan score. `history` is the best plan score found so far in each generation, or null before the first valid plan. `production_change` is the team production of the plan minus the one of the usual rotation. `margin_change` is the push of the plan on the margin, in points.
- `rule_plans` scores 3 simple rules with the same starters and players: `Best 5 play most`, `Equal minutes` and `Predicted minutes`.
- `runs` repeats the genetic algorithm 10 times. The players come in a different order each time, so the search takes a different path.
- `gains` holds the 3 players who gain the most minutes in plan B, and `new_starters` who starts now. `cost` and the `win_chance` of a plan B are null when the other players have no plan.
- `reasons` are simple rules that compare the 2 teams: what we lose to injuries, their rebounds and passing against ours, their best player out, and a low win chance. Each one gives a need and a judgment from 2 to 5. The judgments become the pairs and the weights of the plan named `matchup`.

## Trades

The trades use the same planner for 2 teams. Read [Judge and find a trade](TRADES.md).
