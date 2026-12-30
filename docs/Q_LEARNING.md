# Learn the rest rule from experience

This guide says if a coach assistant can learn when to rest the starters, instead of calculating it. We compare Q-learning with the exact solution of the [last quarter problem](CLOSING.md). It is a study. The app does not use Q-learning.

**The result in 1 line:** keep the exact solution. Q-learning finds nearly the same rule, but it needs about 1 million simulated games, and the simulator is the same model that the exact solution uses. The real games alone are too few and too one-sided.

## The 2 ways to solve the problem

The problem is a Markov decision process (MDP). The state is the time and the lead, and the action is to play or to rest the starters. The coach pays a small price for each starter minute, and a win is worth 1.

| | Exact solution (the app) | Q-learning |
|---|---|---|
| Needs | The chance of each next lead | Examples: state, action, reward and next state |
| Works | From the last step to the first, over all the states | 1 example at a time |
| Gives | The best rule of the model | An estimate that gets better with more examples |

Q-learning keeps a table Q with the value of each action in each state. After each move, it corrects 1 number:

```
target   = reward + gamma x the best Q of the next state   (at the end of the game: only the reward)
Q(s, a) <- Q(s, a) + alpha x (target - Q(s, a))
```

- **alpha** (the learning rate) is the size of the correction.
- **gamma** (the discount) is the weight of later rewards.
- **epsilon** (the exploration) is the chance of a random action. Without it, the agent never tries the other action again.

All the values below are in points of win chance: 1 point is 1 win in 100 games. They use the careful price, which the page shows first.

## Use no discount

A game has a fixed end, so gamma is 1. A win counts the same at any minute.

| Gamma | Rest from this lead / deficit, with 12 minutes left | Value lost |
|---|---|---|
| 1 | 26 / 24 | 0 |
| 0.99 | 26 / 23 | 0.00002 |
| 0.95 | 25 / 23 | 0.0004 |
| 0.9 | 24 / 22 | 0.0011 |

A discount makes the final win smaller, but the price of the minutes is paid now. So the rule rests 1 or 2 points too soon. The loss is tiny here, because the game has only 6 steps.

## Part 1: learn from simulated games

The simulator draws the next lead from the chances that we learned from 4,117 real games. We tried 9 settings with 5 random seeds each. The table shows the value that the learned rule loses against the exact one, as the mean of the seeds.

| Learning rate | Exploration | 10,000 games | 100,000 games | 1,000,000 games | Same action, 1,000,000 games |
|---|---|---|---|---|---|
| Constant 0.1 | 10% | 6.233 | 2.704 | 2.731 | 76.2% |
| Constant 0.1 | 30% | 3.313 | 3.175 | 3.122 | 76.4% |
| Constant 0.1 | 100% falling to 5% | 2.746 | 3.147 | 2.485 | 75.6% |
| Constant 0.01 | 10% | 10.042 | 8.593 | 0.268 | 90.1% |
| Constant 0.01 | 30% | 9.732 | 3.397 | 0.283 | 93.3% |
| Constant 0.01 | 100% falling to 5% | 4.564 | 0.455 | 0.299 | 92.4% |
| Decay | 10% | 2.925 | 0.194 | 0.019 | 97.8% |
| Decay | 30% | 1.308 | 0.136 | 0.006 | 98.6% |
| Decay | 100% falling to 5% | 1.197 | 0.144 | 0.006 | 98.2% |

The last column counts the states by how often a game visits them.

- **A constant learning rate of 0.1 never settles.** Each new game moves the table by 10% of a random result. More games do not help.
- **A constant rate of 0.01 is slow and still moves.**
- **A decaying rate wins.** It is 1 / visits^0.7: large at first and small later.
- **Exploration matters most at the start.** With 10% random actions, the agent learns the rare action late. The 2 other settings are equal at the end.

We gave the best setting (decay, from 100% to 5% of random actions) more games:

| Simulated games | Value lost: mean (lowest to highest seed) | Same action |
|---|---|---|
| 1,000 | 4.7538 (3.7805 to 5.2486) | 60.4% |
| 10,000 | 1.8962 (1.3759 to 2.5682) | 79.6% |
| 100,000 | 0.1591 (0.0784 to 0.2811) | 95.1% |
| 1,000,000 | 0.0097 (0.0013 to 0.0153) | 98.0% |
| 3,000,000 | 0.0077 (0.0033 to 0.0152) | 98.5% |
| 10,000,000 | 0.0003 (0.0002 to 0.0004) | 99.4% |

**Compare with simple rules.** "Never rest" loses 0.158 points and "rest from 20 points" loses 0.060. With 100,000 games, which is 41 full NBA seasons, Q-learning is still no better than "never rest".

**Why it is slow.** The 2 actions are nearly equal close to the limit of the rule, and the result of a game is random. For half of the visits, each action needs 413 or more tries to show which one is better. That count is a lower limit: it takes the later values as known.

## Part 2: learn only from real games

Here the learner sees the 49,332 real moves of 2019-20 to 2023-24 and no transition chances. This is offline learning: it cannot try an action. "Rest" means no starter on court in the middle of the 2 minutes. "Play" means 1 starter or more, and the real number of starters gives the price.

We replay the moves from the last step to the first. The later values are then ready, so 1 pass is enough.

### The real games do not cover the choices

| Lead or deficit | Moves | Coaches rest |
|---|---|---|
| 0 to 9 | 24,630 | 2.6% |
| 10 to 14 | 9,206 | 5.5% |
| 15 to 19 | 6,696 | 16.9% |
| 20 to 24 | 4,240 | 30.4% |
| 25 or more | 4,560 | 50.2% |

- 293 of the 1,452 pairs of state and action never happened.
- Only 24 of the 726 states have 30 moves or more of both actions.

So an action must have enough moves to count. We tried 9 pairs of 2 settings: 1, 3 or 5 leads in each row of the table, and at least 1, 10 or 30 moves. We scored each pair on 2022-23, 2023-24 and 2024-25, each time with only the seasons before. The best pair is 1 lead and 30 moves. It is the most careful pair. With 1 move, the rule rests in close games and loses about 4 points.

### Coaches do not rest at random

Hidden reasons change both the choice of the coach and the next lead. We call this confounding.

- **Starters look useless.** In the first quarter, 1 more starter is worth +0.28 points in 2 minutes. In the last quarter the same comparison gives -0.06 (95% interval: -0.09 to -0.03). Coaches keep the starters when the game is still a fight, and rest them when it is over.
- **Both teams rest together.** With a gap of 15 points or more, the opponent rests in 53% of the moves where we rest, and in 21% of the others.
- **Rest goes on.** With the same gap, a coach who rested in the step before rests again 91% of the time. Otherwise he rests 16% of the time.

**We separated the 2 problems.** We drew 10 logs of the same size from the model, with the same habits of coaches and no hidden reasons. The table shows the value lost against the exact rule.

| Leads in a row | Fewest moves | Real log | Logs with no hidden reasons: mean (lowest to highest) |
|---|---|---|---|
| 1 | 1 | 3.81 | 3.21 (2.28 to 3.81) |
| 1 | 10 | 0.87 | 0.64 (0.50 to 0.85) |
| 1 | 30 | 0.09 | 0.10 (0.09 to 0.16) |
| 3 | 1 | 3.77 | 3.76 (1.98 to 6.12) |
| 3 | 10 | 2.30 | 0.83 (0.42 to 1.35) |
| 3 | 30 | 1.27 | 0.46 (0.21 to 0.76) |
| 5 | 1 | 4.53 | 3.77 (1.22 to 7.29) |
| 5 | 10 | 3.53 | 1.18 (0.69 to 1.99) |
| 5 | 30 | 1.61 | 0.54 (0.24 to 1.46) |

- **With the careful pair, the loss comes from the few examples.** Both logs lose about 0.1 points.
- **With the looser pairs, the real log usually loses more.** It is above all 10 simulated logs in 6 of the 9 pairs. Hidden reasons can explain it. A wrong model can explain it too, and these games cannot tell the 2 apart.

### The score on 2025-26

We chose everything on earlier seasons and scored the final rules on 2025-26. Each rule replaces the real lineups only when it says rest. The value is the win chance minus the price of the minutes.

| Who decides | Win chance | Starter minutes | Value |
|---|---|---|---|
| Coach | 50.04% | 32.2 | 49.392 |
| Coach with offline Q-learning | 50.04% | 31.3 | 49.409 |
| Coach, rest from 20 points | 50.00% | 28.2 | 49.432 |
| **Coach with the exact rule** | **50.01%** | **27.2** | **49.469** |

| Difference | Value (95% interval) | Starter minutes |
|---|---|---|
| Offline Q-learning minus coach | +0.017 (0.016 to 0.019) | -0.9 |
| Exact rule minus coach | +0.077 (0.068 to 0.086) | -5.0 |
| Offline Q-learning minus exact rule | -0.059 (-0.068 to -0.052) | +4.1 |

The offline rule is safe but shy. It rests only in the last 4 minutes, because only there it has enough examples. It saves 0.9 starter minutes, and the exact rule saves 5.0. After its first "rest", no result turned in 824 team games. The exact rule says rest in 1,252, and 1 result turned.

**This table favours the exact rule.** We learned the moves of the lead again on 2025-26, but the value of a starter still comes from the first quarters. The exact rule uses the same value.

**A score without the model does not work.** We also weighted the real games in which the coach did what the rule says (importance sampling). The correct weights have a mean of 1.

| Rule | Games that agree | Worth this many games | Mean weight | Gain on the coach (95% interval) |
|---|---|---|---|---|
| Exact rule | 1,417 of 2,458 | 358 | 0.99 | -1.4 points (-6.2 to 3.3) |
| Offline Q-learning | 2,062 of 2,458 | 1,599 | 1.02 | -0.5 points (-1.8 to 0.9) |
| Rest from 20 points | 1,690 of 2,458 | 571 | 0.87 | -3.5 points (-6.5 to 0.3) |

The differences that we look for are under 0.1 points, and these intervals are many times wider. So the real games cannot confirm or reject any of these rules. Our first version of this score ignored what the coach did in the step before, and its result on 2025-26 made no sense. We corrected it, checked it on 2024-25 and scored the same rules again. The rules did not change.

## When learning is worth it

| Situation | Use |
|---|---|
| The chances of the next state are known or easy to measure, and the states are few | The exact solution. This is our case: 726 states, solved in less than 1 second |
| The states are too many for a table, but a simulator exists | Learning on the simulator |
| No model exists, and the agent can try both actions many times at a low cost | Q-learning from experience |
| Only a log of human choices exists | Be careful: learn only where the log has both actions, and measure the effect of the action somewhere fair |

A coach cannot rest his starters at random in close games to teach a computer. So exploration has a real cost here.

## Is the last quarter a true MDP?

In an MDP, the state holds all that the next step needs (the Markov property). We tested if the last move of the lead helps to predict the next one, after the lead, the time and the strength of the teams.

| Minutes left | 10 | 8 | 6 | 4 | 2 |
|---|---|---|---|---|---|
| Points kept of each point of the last move | -0.02 | -0.04 | -0.04 | 0.00 | 0.00 |

With 8 and 6 minutes left the effect is real but small: after a run of 10 points, the next move is 0.4 points lower. So the state is a good summary of the score. The state leaves out the lineup of the opponent, fouls and tired players.

The 3 problems of the app use this design:

| Problem | Random part | What to know |
|---|---|---|
| [Last quarter](CLOSING.md) | The next lead, measured on real games | The best fit to an MDP: the action changes the chances |
| [Next games](NEXT_GAMES.md) | Win or loss, from the win model | The effort changes the chance of a win. Tiredness is a limit on the minutes, not a change of the later chances |
| [Substitution order](GAME_PLAN.md) | The game context | The chances of the context are assumptions, and no lineup changes them. So this one is mostly a problem of order |

## Run the study again

```bash
.venv/bin/python scripts/study_q_learning.py reports/q_learning_new
```

It uses 2 processes and takes 8 to 15 minutes on a busy computer. The numbers are in [reports/q_learning](../reports/q_learning/metrics.json).
