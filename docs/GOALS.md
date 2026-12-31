# Choose a plan with your goals

This guide says how the view **What matters tonight** of the Strategy tab turns the goals of the coach into a plan, and what it changes.

**The result in 1 line:** other goals chose another plan for 29 of 30 teams. A coach who puts rest first saves 27 minutes of his 5 key players, and pays 4.0 points of win chance.

## The question

A coach does not always play only to win tonight. He can also want to rest his key players, or to give minutes to the young ones. These goals work against each other. The page shows what each goal costs and asks what matters more.

| Goal | How we measure it |
|---|---|
| Win tonight | The win chance of the plan |
| Rest key players | The minutes of the 5 available players with the most predicted minutes. Fewer is better. |
| Play the young | The minutes of the available players of 23 years or less |

## How it works

1. **Make the plans.** The genetic algorithm makes 8 plans of the same game, with 8, 10 or 12 players and with minute caps of 28, 32 or the usual 36. The page keeps 1 of the plans with the same minutes.
2. **Show the steps.** For each goal, the page shows the distance from the worst plan to the best one. For Boston against Miami: 6.1 points of win chance, 36 minutes of rest and 20 minutes for young players.
3. **Compare the steps.** The coach compares these 3 steps in pairs. The analytic hierarchy process (AHP) turns the answers into weights, with the same method as [the priorities of the stats](GAME_PLAN.md#the-priorities-of-the-coach). A consistency ratio of 0.1 or more gives no advice. The button **Fix them for me** then sets each pair to the ratio of the 2 weights, the closest answers that agree.
4. **Rank the plans.** Each goal goes from 0 (the worst plan) to 1 (the best plan). The score of a plan is the sum of weight x value.

**Why compare the steps and not the goals?** "Is winning more important than rest?" has no good answer without numbers. "Are 6 points of win chance worth more to you than 36 minutes of rest?" has one.

The page also marks a plan that is **never better** than another one: the other plan is at least as good in the 3 goals and better in 1. No weights can make it the best choice alone.

## Why the goals and not only the stats

The view **Style of play** weighs points, rebounds and assists. We measured both on the game after 51 played, for the 30 teams:

| What the coach changes | Effect on the plan |
|---|---|
| Stats: scoring, rebounding or playmaking, against balanced | 1.7 to 2.8 of 240 minutes move. The win chance moves by 0.8 points at most. |
| Goals: rest first, against win first | The key players play 26.7 minutes less. The win chance falls by 4.0 points. |
| Goals: young first, against win first | The young players play 12.7 minutes more. The win chance falls by 2.9 points. |

"First" means 9 times as important as each of the other 2 goals. These are means of the 30 teams. Before 31 December 2026, the win model gave the minutes nearly no weight, and the 2 prices were 0.6 and 0.4 points. Now the plan uses [the value of the players](MODELS.md#the-value-of-a-player), so a minute less of a star has a price.

## Limits

- **The steps depend on the 8 plans.** Another list of plans gives other steps, so a score is only good to compare the plans of 1 game.
- **The page does not know the value of rest.** Rested players had no clear gain in the next game ([the test](DECISION_EVALUATION.md#how-much-a-decision-can-change)). The coach gives the value.
- **The real price of rest can be higher.** The win chance uses the rule of [the game plan](GAME_PLAN.md). In 250 real games of 2021-22 to 2024-25 without the best player, the win model predicts a loss of 2.0 points of margin, and the teams lost 3.5 (95% interval: 2.0 to 5.1). A part of this gap can come from other absences on the same night. So use the steps to compare the plans, and not as an exact price. Read [the rest nights](NEXT_GAMES.md#rest-nights).
- **A team can have few young players.** The step of that goal can then be 0, and the goal changes nothing.

## Route

`POST /season/{team_id}/games/{game_id}/goals`, with the body `{ pairs: { a, b, value }[], locks, profile }`. The goals are `win`, `rest` and `young`. The first answer takes about 6 seconds. New weights for the same game take less than 1 second, because the plans stay in memory.

The types are in `backend/src/ai/decision/goals.py`.

## Run the study again

Start the app, then run this command from the repository root. It takes about 4 minutes:

```bash
.venv/bin/python scripts/study_goals.py reports/goals_new
```

The results are in [reports/goals_player_value](../reports/goals_player_value/metrics.json). The ones of the earlier win models are in [reports/goals_new_rule](../reports/goals_new_rule/metrics.json), [reports/goals_missing_players](../reports/goals_missing_players/metrics.json) and [reports/goals](../reports/goals/metrics.json).
