# Plan one game

This guide says how the app plans a game: which metric each step uses, which method makes it, and which route serves it. The backend owns every rule on this page. The ML service and the decisions service only see numbers and names.

## The chain

| Step | Metric | Method |
|---|---|---|
| 1. Predict each player | Points, rebounds, assists and minutes in the game | Ridge regression, 1 model with 4 targets (`player_performance`) |
| 2. Rate each player | Value per minute | Formula |
| 3. Choose the starters and the minutes | Plan score | Genetic algorithm |
| 4. Predict the game | Home margin, then win chance | Linear regression (`game_result`) |
| 5. Order the substitutions | Value of the 5 players in each block | Markov decision process (MDP) |

## The metrics

- **Production** = points + 1.2 x rebounds + 1.5 x assists. The 3 numbers are `rotation.weights` in `config.yaml`.
- **Value per minute** = predicted production / predicted minutes. A player with too few games this season for the model uses the averages of his last 10 games.
- **Coach priorities** change the production that the plan looks for. Each of the 3 weights (they add up to 1) multiplies its stat by 3 x weight, so equal weights give the standard production. The priorities are choices of the coach, not an algorithm.
- **Plan score** = for each player, value per minute x minutes x position fit, minus `minutes_change_cost` x (minutes - predicted minutes)^2. The cost keeps the plan near the usual role of each player. A player who can play and stays on the bench has a cost too, for the minutes he loses. A player who is out has none. The position fit is 1 in the position of the player and 0.8 in another starting slot. Each starter adds `starter_bonus` (0.05) x his predicted production, so the best players start. We tested it on 60 real games of 2025-26, with the injury report of the day before: the best available player starts in all the plans, and in 67% without the bonus. The plan and the real coach share 3.6 of 5 starters, and 3.1 without it.
- **Team production** = the standard production of a team in 240 minutes. For a plan, it is the sum of value per minute x minutes.
- **Usual rotation** = the 10 available players with the most recent minutes, with their minutes scaled to add up to 240.

## The win chance

The model reads `diff_plan`: the team production of the usual rotation of the home team minus the one of the away team. It uses only what is known before the game: the players whose last game was for the team, and the injury report. It trains on the seasons from 2019, the first with injury reports.

A plan moves the predicted margin:

```
margin with the plan = margin + coefficient of diff_plan x (team production of the plan - team production of the usual rotation)
```

The win chance is the chance that a normal margin, with the spread of the validation errors, is above 0. It always uses the standard production, so the priorities of the coach cannot raise it by themselves.

## Who plays

- A player listed `Out` or `Doubtful` does not play. Every other player plays.
- A lock of the coach wins: `starter` puts the player in the starting five, `out` leaves him out.
- A player plays at most 36 minutes, or 32 when he played the day before.
- `caps` gives the most minutes of a player. The plan of the next games uses it.

## The substitution order

The minutes of the plan never change here. A timeline spreads them over the 4 quarters. Then 1 MDP for each quarter picks the 5 players of each 4-minute block.

- **State:** the block, the blocks left for each player in the quarter, the lineup before, and the game context (balanced, need passing, need rebounds).
- **Action:** a lineup that still lets every player spend his blocks. The first lineup of the game is the starting five.
- **Reward:** the value of the 5 players in the context, minus a cost for each player who comes on. No cost after a break between quarters.
- **Next state:** the context stays the same with chance 0.6, or changes to one of the other 2.

The backend builds the states and sends them to `POST /mdp`.

## Routes

The JSON types are in `frontend/src/api/`. All the paths start with `/season/{team_id}/games/{game_id}`.

| Route | Request | Answer |
|---|---|---|
| `GET /players` | | `GamePlayers` |
| `GET /game-read` | | `GameRead` |
| `POST /plan` | `PlanRequest` | `PlanResult` |
| `POST /plan/win-chance` | `PlanRequest` | `PlanScore` |
| `POST /plan/checks` | `PlanRequest` | `PlanChecks` |
| `POST /substitutions` | `PlanRequest` | `SubstitutionsResult` |

`GET /priorities/profiles` gives the fixed priorities. `POST /priorities/ahp` turns pair comparisons of the coach into weights.

```
PlanRequest   { locks: {player_id: "starter" | "out"}, profile: name | {points, rebounds, assists}, max_rotation: number, caps: {player_id: minutes} }
PlanResult    { lock_error, model_versions, players: PlanPlayer[], plan: GamePlan | null, limits: PlanLimits, rule_plans: {name, objective}[] }
PlanPlayer    { player_id, name, position, production, availability, predicted_minutes, value_per_minute, tired, can_start }
GamePlan      { starters: {player_id, slot}[], minutes: {player_id, minutes}[], objective, feasible, seconds, history }
PlanScore     { request, result: PlanResult, production_change, margin_change, win_probability: number | null }
PlanChecks    { runs: {mean, spread, feasible_share}, contingencies: {player_id, value_change}[] }
GameRead      { game_id, win, availability, team_line, reasons, pairs, priorities, options: {name, score: PlanScore}[], smallest_rotation, production_weight }
SubstitutionsResult { lock_error, error, block_minutes, blocks, contexts, paths, expected_value, states, seconds }
```

- Every field of `PlanRequest` has a default: no locks, `balanced`, 10 players, no caps. `max_rotation` goes from 5 to 12.
- `minutes` of a plan lists only the players who play.
- `objective` is the plan score. `history` is the best plan score found so far in each generation, or null before the first valid plan. `production_change` is the team production of the plan minus the one of the usual rotation. `margin_change` is its push on the margin, in points.
- `production_weight` is the coefficient of `diff_plan`: the points of margin for 1 unit of production.
- `rule_plans` scores 3 simple rules with the same starters and players: `Best 5 play most`, `Equal minutes` and `Predicted minutes`.
- `runs` repeats the genetic algorithm 10 times. The players come in a different order each time, so the search takes a different path.
- `contingencies` plans the game again without each `Questionable` player of the plan.
- `reasons` are simple rules that compare the 2 teams: what we lose to injuries, their rebounds and passing against ours, their best player out, and a low win chance. Each one gives a need and a judgment from 2 to 5. The judgments become the pairs and the weights of the plan named `matchup`.

## Trades

`POST /season/{team_id}/games/{game_id}/trade` plans the game twice: with the players of the team, then with the players after a trade with the opponent.

```
TradeRequest { send: player_id[], receive: player_id[], profile }
TradeResult  { before: PlanResult, after: PlanResult, value_change: number | null }
```

`value_change` is the plan score after the trade minus the one before. It is null when one of the 2 plans does not exist. A received player keeps his own predictions, his injury status and his days of rest. A player who is not in the right team gives status 422, and so does a trade with nobody.
