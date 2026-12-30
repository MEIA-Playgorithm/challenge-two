# Rest the starters in the last quarter

This guide says how the app decides when the starters can rest, and what the test on real games shows. The page is the tab **Last quarter** of the Game plan.

**The result in 1 line:** in 2025-26, the careful rule said rest in 1,252 team games, and the result turned in 1 of them. The starters still played 10 more minutes in those games, added over the 5 of them.

## The question

A coach with a large lead wants to rest his best players. If he does it too soon, he can lose the game. If he does it too late, he spends minutes for nothing. The answer changes with the lead and with the time left, so 1 fixed number of points is not enough.

## The Markov decision process

| Part | What it holds |
|---|---|
| State | The minutes left (12, 10, 8, 6, 4 or 2) and the lead, from -60 to 60 points |
| Action | `play`: the usual lineups of a close game. `rest`: no starter on court |
| Next state | The lead 2 minutes later, with the chance of each value |
| Discount | None: the quarter has an end, so a win counts the same at any time |
| Reward | At the end: 1 for a win, 0.5 for a tie and 0 for a loss. In each step: minus the price of the starter minutes |

The backend builds the 727 states and sends them to `POST /mdp`. The policy can change its mind: when the lead shrinks, the starters come back.

**The price** is the win chance that the coach gives up for 1 minute of rest of 1 starter. The coach picks it:

| Risk | Price of 10 starter minutes |
|---|---|
| Careful | 0.2 points of win chance |
| Normal | 0.5 points |
| Bold | 1 point |

A starter minute is 1 minute of 1 starter. So 5 starters who rest for 2 minutes save 10 starter minutes.

## What the model learned

`scripts/study_closing.py` rebuilds the score and the players on court every 2 minutes from the play-by-play. It learns from 4,117 games of 2019-20 to 2023-24. The source names no starters in 2021-22, so that season takes no part.

- **The lead.** In each step, a lead loses 1% to 6% of its size and then moves by chance. The model keeps the real sizes of these moves.
- **The stronger team.** 1 point of difference in the mean margin of the season adds 0.03 to 0.06 points in each 2 minutes. The app uses the predicted margin of the game.
- **A starter.** 1 more starter than the opponent is worth 0.28 points in 2 minutes (95% interval: 0.22 to 0.33).

**We measure the starters in the first quarter.** In the last quarter, the score decides who plays: coaches rest their starters in games that are already won. A comparison there finds no value in the starters, which is wrong. In the first quarter, the usual rotation decides who plays, so the comparison is fair.

## The rule

The starters rest from this lead on. The table is for 2 equal teams. The first number is a lead, and the second one a deficit.

| Minutes left | 12 | 10 | 8 | 6 | 4 | 2 |
|---|---|---|---|---|---|---|
| Careful | 26 / 24 | 24 / 22 | 22 / 20 | 19 / 17 | 16 / 15 | 12 / 11 |
| Normal | 22 / 20 | 21 / 19 | 19 / 17 | 17 / 15 | 14 / 13 | 11 / 10 |
| Bold | 20 / 17 | 18 / 16 | 17 / 14 | 15 / 13 | 13 / 11 | 10 / 9 |

## The test on real games

We chose nothing on the season 2025-26. For each team in each game, we take the first moment when the rule says rest.

| Risk | Team games with rest | Result turned | Starter minutes after that moment |
|---|---|---|---|
| Careful | 1,252 of 2,458 | 1 | 10.0 |
| Normal | 1,356 | 2 | 13.5 |
| Bold | 1,488 | 6 | 16.5 |

In 2024-25, the careful rule said rest in 1,203 team games, and 3 results turned.

**The win chance is right.** We compared it with the real results in groups of 10 points. The mean difference is 0.7 points in 2025-26 and 0.9 in 2024-25.

## The rule against real coaches and simple rules

This table uses the model and the scores of 2025-26 at the start of the last quarter. "Coach" uses the real lineups at each lead and time. The other rows use the same lineups, except when the rule says rest.

| Who decides | Win chance | Starter minutes in the last quarter |
|---|---|---|
| Coach | 50.18% | 32.3 |
| Coach, rest from 25 points | 50.18% | 30.5 |
| Coach, rest from 22 points | 50.17% | 29.5 |
| Coach, rest from 20 points | 50.15% | 28.5 |
| **Coach with the careful rule** | **50.16%** | **27.5** |
| Coach, rest from 18 points | 50.09% | 27.1 |
| Coach with the normal rule | 50.09% | 25.4 |
| Coach, rest from 15 points | 49.90% | 24.4 |

- **The careful rule saves 4.9 starter minutes for each team in each game**, for 0.02 points of win chance.
- **It is better than a fixed lead.** Against "rest from 20 points", it saves 1 more minute and keeps more win chance. A fixed lead waits too long at the end and rests too soon at the start.

## What the test does not show

- **The real games kept their starters.** In the real games, the starters often played on after the rule said rest. So the count of turned results alone does not prove that rest is safe. The model adds the cost of the rest with the value of a starter.
- **A larger value of a starter changes little.** With 2 times the value, the careful rule waits for 0 to 3 more points. Against the coach, it then saves 3.8 starter minutes instead of 4.9.
- **We do not know how much the rest helps.** Rested players had no clear gain in the next game ([the test](DECISION_EVALUATION.md#how-much-a-decision-can-change)). The rule saves minutes. The coach decides what they are worth, through the price.
- **All starters count the same.** The model does not know fouls, injuries or the names of the players.
- **Can the app learn the rule from games instead?** We tried Q-learning, on simulated and on real games. The exact solution is better here. Read [Learn the rest rule from experience](Q_LEARNING.md).

## Your own games

The page also shows the real last quarters of your team before the replay point. For Boston after 51 games, the careful rule said rest in 24 of them. From there, the starters still played 250 minutes in total, and no result turned. These games use the rule for 2 equal teams.

## Route

`GET /season/{team_id}/games/{game_id}/closing?risk=careful`

The answer holds the advice of each moment for the leads from -30 to 30 (`moments`), the past games (`past`) and the results of the test (`proof`). The types are in `backend/src/ai/decision/closing.py`.

## Run the study again

```bash
.venv/bin/python scripts/study_closing.py reports/closing_new
```

It takes about 30 seconds. The results are in [reports/closing](../reports/closing/metrics.json). The app reads its copy of `closing_model.json` and `closing_games.json` in `backend/evidence/`.
