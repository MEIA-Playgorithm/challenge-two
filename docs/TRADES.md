# Judge and find a trade

The Trades page answers 2 questions of a coach: "Is this trade good for us, and would the other team accept?" and "Which trade helps both teams?". This guide gives the rules, the proof and the limits.

The size of our estimates agrees with the real trades of 6 seasons. But 1 real change is mostly luck, and our sign is right only 53% of the time. Use the answer to start a talk, not to decide a trade.

## Judge a trade

The page works with any of the other 29 teams. It uses only what is known before your next game: the box scores of earlier days and the latest injury report of each team.

1. **Plan both teams.** The genetic algorithm of the [game plan](GAME_PLAN.md) gives the minutes of each team before and after the trade. Every player counts as rested, and the starting-five coefficients do not count.
2. **Measure the value.** Each player has 1 value: the points that he moves the margin in 48 minutes ([how](MODELS.md#the-value-of-a-player)). The value of a plan is the mean of its players, weighted by their minutes.
3. **Turn it into points.** Points in an average game = coefficient of `diff_lineup_value` x change in value. In the active model, 1 point of value is worth 0.85 points of margin. This is the price of an absence and of a plan too.
4. **Turn it into wins.** The change moves the predicted margin of each game left. The sum of the new win chances minus the sum of the old ones is the change in expected wins.

**No trade counts as 0.** A team can bench a weak player without a trade. So we compare the trade with the better of 2 plans: the plan of today, and the plan with the sent players on the bench. Without this rule, sending away any weak player looks like a gain.

| Verdict | Your change | Their change |
|---|---|---|
| Both teams gain | 0.15 points or more | 0.15 points or more |
| Only you gain. They would refuse | 0.15 points or more | Less than 0.15 |
| You gain nothing | Between -0.15 and 0.15 | Any |
| You lose | -0.15 points or less | Any |

**Why 0.15 points?** The plan moves minutes in steps of 4. The 5 players of a team with the most minutes are worth 9.8 points more than the next 5 (2024-25). So 1 step from a bench player to a regular is worth about 0.16 points. A smaller change can be a rounding of the plan.

The page keeps the plan score as a detail, under "Minutes before and after".

## Find a trade that both teams accept

1. **List the swaps.** We try every swap of 1 or 2 players for 1 or 2 players, about 2,000 to 3,500 for a pair of teams. A player needs 12 recent minutes and must be able to play. You can mark players to keep, and tick players that you want.
2. **Screen them.** A quick sum replaces the planner: the 10 players with the most minutes, scaled to 240 minutes. This is the usual rotation of the win chance model. We keep the swaps where both teams gain.
3. **Check the best 5.** The planner plans both teams again for the 5 best swaps, with at most 1 swap for each group of players to receive. A swap stays only when each team gains 0.15 points or more.
4. **Rank them.** We use the Nash bargaining solution: the largest product of the 2 gains in expected wins. The point of disagreement is no trade. The product prefers a fair deal: gains of 4 and 4 (product 16) beat gains of 9 and 1 (product 9). The gains keep 4 decimals. With 2 decimals, a small gain near the end of the season became 0 and could not be ranked. This is a cooperative model, where 2 teams agree on a deal. It is not the Nash equilibrium, where each side chooses alone.

When no swap passes, the page says so. The search checks only the best 5 swaps with the planner, so it can miss a trade. With the old price, we checked up to 40 swaps for 5 teams, and it missed 2 small trades. We did not repeat this check with the new price.

The first search with a team took 3 to 9 seconds, with a median of 4. The same search again is instant, because the answer stays in memory.

## Why both teams can gain

A game has 240 minutes for each team. A swap of 1 player for 1 player moves production from one team to the other, so 1 team mostly gains what the other loses. A swap of 2 for 1 can help both: a team with a deep bench fills the free minutes well, and a team with a thin bench needs the second player.

**Search every team** in the Trades page runs this search with the 29 other teams, 2 at a time, and lists the trades as they come. The whole search took 75 to 114 seconds in 3 runs. After that it took less than 1 second, because the backend keeps the answers until it restarts.

Such trades are rare in the model. On 31 December 2026 we searched for Boston before the game of 6 February 2026, with each of the 29 other teams. Only 1 team has a trade that passes: Derrick White for Luguentz Dort and Aaron Wiggins of Oklahoma City. Boston gains 0.21 points in an average game, and Oklahoma City 0.90. For the other 28 teams, the page says that it found no trade.

Our first version had false gains. It offered 2 regulars for a player with 4 minutes a game, because his value per minute was high in those few minutes. The 12 minutes and the rule of no trade remove these.

## The proof on real moves

`scripts/study_trades.py` reads the regular seasons 2019-20 to 2024-25. It finds the players who changed team in a season, with 5 games or more and 12 minutes or more on average for both teams. Moves of a team less than 14 days apart are 1 event.

For each event we compare 2 numbers:

- **Predicted:** the change in the value of the usual rotation x 0.85. It uses only games before the move.
- **Real:** the mean margin in the 20 games after the move minus the 20 games before it, without the home court and the strength of the opponents.

We ran the same 188 events (232 moves) with the old price, the production, and with the value of the players:

| Measure | Production, the old price | Value of the players, used now |
|---|---|---|
| Correlation | 0.13 (-0.04 to 0.29) | **0.20 (0.06 to 0.32)** |
| Slope (1 is perfect) | 4.34 (-1.27 to 9.21) | **1.27 (0.39 to 2.00)** |
| Right sign | 49% (42% to 57%) | 53% (46% to 61%) |
| Error saved against "no change", in points | 0.02 (-0.01 to 0.04) | **0.15 (0.04 to 0.25)** |

**The new price passes a test that the old one failed.** The slope is close to 1, so the size of the prediction is about right. The prediction is better than "nothing changes". No interval of these 3 measures holds the value of a useless prediction.

**What it does not prove.**

- **1 trade is still mostly luck.** A real change is 4.4 points on average, from luck, injuries and the schedule. Our predicted change is 0.60 points. So the prediction removes only 3% of the error.
- **The sign is not proven.** 53% is close to a coin. Small predicted changes have no clear sign. That is why the page says "no clear difference" for small gains.
- **The same seasons gave the numbers of the value.** We chose them to predict games, not trades. But the trades of 2021-22 to 2024-25 are not a fully new test.

Run it from the repository root:

```
.venv/bin/python scripts/study_trades.py reports/trades_new
```

The option `--price production` gives the old price. The option `--weight` changes the points of margin for 1 unit of the price.

The results are in [reports/trades_value](../reports/trades_value/metrics.json). The ones of the old price are in [reports/trades_missing_players](../reports/trades_missing_players/metrics.json) and [reports/trades](../reports/trades/metrics.json).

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
