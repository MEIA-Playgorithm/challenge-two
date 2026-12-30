# Judge and find a trade

The Trades page answers 2 questions of a coach: "Is this trade good for us, and would the other team accept?" and "Which trade helps both teams?". This guide gives the rules, the proof and the limits.

The proof is weak. Real trades do not confirm the size or the sign of our estimates. Use the answer to start a talk, not to decide a trade.

## Judge a trade

The page works with any of the other 29 teams. It uses only what is known before your next game: the box scores of earlier days and the latest injury report of each team.

1. **Plan both teams.** The genetic algorithm of the [game plan](GAME_PLAN.md) gives the minutes of each team before and after the trade. Every player counts as rested, and the starting-five coefficients do not count.
2. **Measure the production.** The production of a plan is the sum of value per minute x minutes.
3. **Turn it into points.** Points in an average game = coefficient of `diff_plan` x change in production. This is the rule of the win chance of a plan. In the active model, 1 unit of production is worth 0.025 points. It was 0.057 before the model had an input for [the missing players](MODELS.md#the-missing-players). So each gain is now less than half as large.
4. **Turn it into wins.** The change moves the predicted margin of each game left. The sum of the new win chances minus the sum of the old ones is the change in expected wins.

**No trade counts as 0.** A team can bench a weak player without a trade. So we compare the trade with the better of 2 plans: the plan of today, and the plan with the sent players on the bench. Without this rule, sending away any weak player looks like a gain.

| Verdict | Your change | Their change |
|---|---|---|
| Both teams gain | 0.05 points or more | 0.05 points or more |
| Only you gain. They would refuse | 0.05 points or more | Less than 0.05 |
| You gain nothing | Between -0.05 and 0.05 | Any |
| You lose | -0.05 points or less | Any |

**Why 0.05 points?** The plan moves minutes in steps of 4. Moving 1 step from a bench player to a regular adds about 4 x 0.45 = 1.8 units, which is about 0.05 points. The limit was 0.1 with the old weight. It is the same step of the plan, so the rule did not get easier. A smaller change can be a rounding of the plan.

The page keeps the plan score as a detail, under "Minutes before and after".

## Find a trade that both teams accept

1. **List the swaps.** We try every swap of 1 or 2 players for 1 or 2 players, about 2,000 to 3,500 for a pair of teams. A player needs 12 recent minutes and must be able to play. You can mark players to keep, and tick players that you want.
2. **Screen them.** A quick sum replaces the planner: the 10 players with the most minutes, scaled to 240 minutes. This is the usual rotation of the win chance model. We keep the swaps where both teams gain.
3. **Check the best 5.** The planner plans both teams again for the 5 best swaps, with at most 1 swap for each group of players to receive. A swap stays only when each team gains 0.05 points or more.
4. **Rank them.** We use the Nash bargaining solution: the largest product of the 2 gains in expected wins. The point of disagreement is no trade. The product prefers a fair deal: gains of 4 and 4 (product 16) beat gains of 9 and 1 (product 9). The gains keep 4 decimals. With 2 decimals, a small gain near the end of the season became 0 and could not be ranked. This is a cooperative model, where 2 teams agree on a deal. It is not the Nash equilibrium, where each side chooses alone.

When no swap passes, the page says so. The search checks only the best 5 swaps with the planner, so it can miss a trade. We checked up to 40 swaps with the planner for 5 teams (156 swaps). It missed 2 trades, 1 with Milwaukee and 1 with Brooklyn, with gains of 0.05 to 0.08 points.

The first search with a team took 3 to 9 seconds, with a median of 4. The same search again is instant, because the answer stays in memory.

## Why both teams can gain

A game has 240 minutes for each team. A swap of 1 player for 1 player moves production from one team to the other, so 1 team mostly gains what the other loses. A swap of 2 for 1 can help both: a team with a deep bench fills the free minutes well, and a team with a thin bench needs the second player.

**Search every team** in the Trades page runs this search with the 29 other teams, 2 at a time, and lists the trades as they come. The whole search took 75 to 114 seconds in 3 runs. After that it took less than 1 second, because the backend keeps the answers until it restarts.

Such trades are rare in the model. On 30 December 2026 we ran `POST /season/1610612738/games/0022500741/trade/search` (Boston, game of 6 February 2026) with each of the 29 other teams:

- 4 teams have a trade that passes: Cleveland, the LA Clippers, New York and Portland. The search finds 1 trade with each of them.
- For the other 25 teams, the page says that it found no trade.
- All 4 trades are Jaylen Brown and a bench player for 1 or 2 regulars, mostly a star.
- Each gain is small: 0.06 to 0.14 points in an average game, or 0.04 to 0.12 wins in the games left.
- With the old win model, 5 teams had a trade that passed, with gains of 0.10 to 0.35 points.

Our first version had false gains. It offered 2 regulars for a player with 4 minutes a game, because his value per minute was high in those few minutes. The 12 minutes and the rule of no trade remove these.

## The proof on real moves

`scripts/study_trades.py` reads the regular seasons 2019-20 to 2024-25. It finds the players who changed team in a season, with 5 games or more and 12 minutes or more on average for both teams. Moves of a team less than 14 days apart are 1 event.

For each event we compare 2 numbers:

- **Predicted:** the change in production of the quick sum x 0.025. It uses only games before the move.
- **Real:** the mean margin in the 20 games after the move minus the 20 games before it, without the home court and the strength of the opponents.

| Measure (188 events, 232 moves) | Result | 95% interval |
|---|---|---|
| Correlation | 0.13 | -0.04 to 0.29 |
| Slope (1 is perfect) | 4.34 | -1.27 to 9.21 |
| Right sign | 49% | 42% to 57% |
| Mean error of the prediction | 4.36 points | 3.76 to 4.99 |
| Mean error of "no change" | 4.38 points | 3.78 to 5.01 |
| Error saved by the prediction | 0.02 points | -0.01 to 0.04 |

**The study does not support the valuation.** Each interval holds the value of a useless prediction. The sign is right half of the time, like a coin.

The study cannot reject the valuation either. A real change is 4.4 points on average, mostly luck, injuries and schedule. Our predicted change is 0.13 points on average. An effect this small is hard to see in 188 events.

The coefficient 0.025 comes from a model that learned from the same seasons. It changes the slope and the errors, but not the correlation or the signs. With the old weight of 0.057, the slope was 1.89 and the prediction saved 0.03 points.

Run it from the repository root:

```
.venv/bin/python scripts/study_trades.py reports/trades_new
```

The option `--weight` holds the coefficient of `diff_plan` in the active model. Without it, the script uses the one of the active model, 0.0247.

The results are in [reports/trades_missing_players](../reports/trades_missing_players/metrics.json). The ones of the old model are in [reports/trades](../reports/trades/metrics.json).

## What it ignores

- Salaries, contracts, draft picks and the trade deadline.
- Defence beyond the box score, and team chemistry.
- The return of injured players. A player who is out now counts as out for all the games left.
- A new role: a player keeps his value per minute in the new team.

## Routes

| Route | Body | Answer |
|---|---|---|
| `GET /season/{team_id}/games/{game_id}/trade/players/{roster_team_id}` | None | `GamePlayers` of any team on the day of your game |
| `POST /season/{team_id}/games/{game_id}/trade` | `partner_id`, `send`, `receive` | `TradeResult`: the verdict and 1 `TradeSide` for each team |
| `POST /season/{team_id}/games/{game_id}/trade/search` | `partner_id`, `untouchable`, `wanted` | `TradeSearch`: the trades, the best first, and the number of swaps tried |

A `TradeSide` holds `margin_change`, `wins_change`, `wins_left`, `games_left`, `bench_instead`, the plans `before` and `after`, and `value_change` (the change of the plan score). The changes are null when a plan does not exist. A player who is not in the right team gives status 422. So do a trade with nobody and a trade with your own team.

The rules are in `backend/src/ai/decision/trade.py`, and the plans in `trade_service.py`.
