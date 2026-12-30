# Plan the next games

This guide says how the app plans several games in a row. It uses the player forecasts, the plan and the win chance of [one game](GAME_PLAN.md). The Next games tab answers 2 questions, for the goal of the coach: win at least X of the next N games.

1. **Rest nights** (the view Nights off): which game should each key player miss?
2. **Effort** (the view Minutes limit): how hard should the team play each game? A Markov decision process (MDP) chooses. The rest of this guide, after the rest nights, is about it.

The rest nights come first, because a missing player moves the win chance more than an effort does.

## Rest nights

The coach ticks the players who need 1 night each. The app finds the nights.

1. **Key players:** the 6 available players with the most predicted minutes. A player who is locked out tonight is not in the table.
2. **The cost of a night:** the genetic algorithm plans the game with everybody, and again without the player. The cost is the first win chance minus the second one.
3. **The best nights:** the app scores every way to give each ticked player 1 of the next 5 games. It keeps the one with the best chance of the goal.

At most 2 players rest on the same night, and at most 4 players get a night. The app plans the game without each pair too, because 2 stars on the same night can cost more than the sum of their costs.

**Why not the MDP?** With 4 players and 5 games there are at most 540 choices, so the app compares all of them. The answer is exact and easy to check. The coach also tells the players their nights before the games, so the choice does not wait for the results.

The priorities and the size of the rotation of the coach apply to every game. The locks apply to the first game only, and a player locked as a starter cannot rest in it. The age rule of the effort (below) does not apply: here the coach chooses who rests. Games with the same tired players are the same problem, so the app plans them once and keeps the answer in memory.

**What it is worth.** We rested the 2 players with the most predicted minutes in 60 windows of 5 games of 2025-26, with the goal of 3 wins. The numbers come from the win model, so they say how much the choice can change and not what happened. Each interval holds 95%.

| The best nights against | Windows | Chance of the goal | Wins |
|---|---|---|---|
| Both on the second game of a back-to-back | 44 | +0.33 points (0.21 to 0.46) | +0.009 |
| Random nights | 60 | +0.40 points (0.32 to 0.48) | +0.012 |
| The worst nights | 60 | +0.65 points (0.54 to 0.77) | +0.019 |

So the choice of the night is close to a tie. A night of the top player costs 4.62 points of win chance (4.32 to 4.93), and the cost moves by only 1.22 points between his 5 games. The 2 nights of rest together cost 0.07 wins in 5 games. **Who rests matters, and when hardly matters.** The advice for the coach is to rest the players when their bodies need it: the back-to-back costs little more. The tab says so when the gap is under 1 point.

**The costs can still be too low.** The model now has an input for [the missing players](MODELS.md#the-missing-players), and the cost of a night is about 3 times the old one (1.46 points). But teams lose more than the model predicts without their best player. Read [the price of an absence](DECISION_EVALUATION.md#the-rest-nights-and-plan-b).

### Route

`POST /season/{team_id}/games/{game_id}/rest`

```
RestRequest { games: 1 to 5, target: number, resting: player_id[], locks, profile, max_rotation }
RestPlan    { games: RestGame[], players: RestPlayer[], target, most_on_a_night, nobody: RestChoice, choices: RestChoice[], compared }
RestGame    { game_id, date, opponent_id, home, back_to_back, win_chance }
RestPlayer  { player_id, name, predicted_minutes, costs: (number | null)[], cheapest: number | null }
RestChoice  { name, nights: {player_id: game_id}, win_chances: number[], expected_wins, target_probability }
```

- `costs` has 1 value for each game, as a part of 1. It is null when the player cannot rest in the game. A cost below 0 means that the plan without him has a better win chance.
- `choices` holds `best`, `back_to_back` (everybody rests in the second game of the first back-to-back, when the window has one) and `worst`. It is empty when nobody is ticked.
- `compared` is the number of choices that the app scored.

## Effort

The coach chooses 1 effort for each game. The effort is the most minutes that a player can play in the game.

| Effort | Most minutes of a player |
|---|---|
| `light` | 28 |
| `normal` | 32 |
| `push` | 36 |

Two rules limit the efforts, because the players must last for all the games:

- **Budget:** the most minutes of all the games add up to at most 32 x the number of games.
- **Back-to-back:** the most minutes of 2 games on 2 days in a row add up to at most 64.

The effort caps every player, so these 2 rules also limit each player: at most 96 minutes in 3 games, and 64 in a back-to-back. So a `push` in 1 game needs a `light` in another one. With 1 game left there is no limit.

A player aged 33 or more sits out the second game of a back-to-back (load management). A lock of the coach on the first game wins over this rule. A team needs 8 players to fill 240 minutes, because a tired player plays 32 minutes at most. When the rest leaves fewer than 8, the youngest of these players play.

## The win chance of each effort

For each game and each effort:

1. The genetic algorithm plans the game with the effort as the cap of every player.
2. The plan moves the predicted margin of the game, as in the guide of one game. The win chance follows.

Only what is known before the first game counts. The later games use the same players and forecasts as the first one, with the rest days of the schedule. A player who is out for the first game stays out. In a back-to-back, every player is tired. The priorities, the locks and the size of the rotation of the coach apply to the first game. The later games use balanced priorities and 10 players.

## The MDP

- **State:** the game, the wins so far, the minutes left in the budget, and the effort of the game before.
- **Action:** an effort that respects the 2 rules and leaves at least a `light` for each later game.
- **Next state:** the next game, with 1 more win (the win chance of the effort) or with the same wins.
- **Reward:** 1 at the end when the goal is reached, else 0. So the value of the first state is the chance of the goal.

The actions go from `light` to `push`, and the first one wins a tie. So the policy never asks for more effort than the goal needs. The policy depends on the results: it can say `normal` after a win and `push` after a loss.

The backend builds the states and sends them to `POST /mdp`. The games count as independent.

## Comparison

The app compares 3 ways to choose the efforts:

| Name | Rule |
|---|---|
| `mdp` | The policy of the MDP |
| `closest_game` | The efforts that push the game nearest to 50%, inside the 2 rules |
| `game_by_game` | In each game, the most effort that the rules allow |

## Route

`POST /season/{team_id}/games/{game_id}/horizon`

```
HorizonRequest  { games: 1 to 5, target: number, locks, profile, max_rotation }
HorizonPlan     { games: HorizonGame[], players: {player_id, name, load_managed: string | null}[], budget, back_to_back_budget, target, strategies: HorizonStrategy[], caps: {player_id: minutes}, states }
HorizonGame     { game_id, date, opponent_id, home, back_to_back, win_chance, effort_chances: {light, normal, push}, swing }
HorizonStrategy { name, games: {game_id, effort, win_probability, minutes: {player_id, minutes}[], resting: string[]}[], expected_wins, target_probability, policy: {game_id, wins, effort}[] }
```

- `win_chance` is the model before any plan. `effort_chances` are the win chances with the plan of each effort. An effort with no possible plan is null.
- `swing` is the chance of the goal if the game is won minus the chance if it is lost, with the first strategy.
- `strategies` holds `mdp` first. Its `games` follow the more likely result of each game. Its `policy` lists the effort for each game and each number of wins that can happen. When 2 ways to the same wins leave different minutes, it shows the effort of the more likely way. The other 2 strategies have an empty `policy`.
- `target_probability` is the chance of the goal. `expected_wins` is the mean number of wins.
- `caps` holds the most minutes of each player in the first game, with the effort of the MDP. A player who rests for load management has 0. The page uses them as the caps of the plan.
- `resting` lists the players with 20 or more predicted minutes who do not play because of load management.
- `back_to_back` is true when the team played the day before, also for the first game.
- `load_managed` gives the reason, for example `age 34`.
- `states` is the number of states of the MDP.
- A `target` above the number of games gives status 422. When fewer games are left in the season, the plan holds only those.
