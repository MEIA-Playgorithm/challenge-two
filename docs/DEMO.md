# Show the app in 30 minutes

This guide gives an order for the demo, with the numbers that each screen shows. The demo has no slides, so the app tells the story. The numbers come from the active models of 30 December 2026: train the models again, and small differences are possible.

## The story

Boston has played 51 games. The next game is at home against Miami, on 6 February 2026. The coach must choose who plays, how long, in what order and when the best players rest. The app knows only what the coach knew on that day.

## Before the demo

1. Start the services: `docker compose up -d`
2. Open http://localhost:4173 and check that the 4 services are **Online** and the 5 models are **Trained**.
3. Choose **Boston Celtics** and move the slider to **51** games played.
4. Open **Season**, then **Prediction errors**. The first time takes about 6 seconds, and later it is instant.
5. Close the browser tab and open a new one. This clears the plans that you tried.

Some answers need a few seconds, so talk while the app works. On our computer, the search of a trade takes 4 to 7 seconds, and the plans without 1 player take 4. The goals and the rest nights take 3 to 4 seconds the first time, and later less than 1.

## The order

| Minutes | Screen | What to do | What to say |
|---|---|---|---|
| 0 to 2 | Home | Show the replay point. | Everything after the replay point is hidden, so the app cannot see the future. |
| 2 to 5 | Predictions | Show the win chance and its reasons. Open the players of both teams. | Linear regression gives Boston 63%. The Elo rating and the last season are the largest push, with +2.7 points. Ridge regression predicts each player, with an 80% range. Tatum is out on the injury report. Norman Powell of Miami is not on it, but he missed 3 games, so the app counts him as absent. |
| 5 to 8 | Game plan, Matchup | Read "What this game needs". | Miami passes better, with 30.6 assists against 25.9, and has more centres. The AHP turns these needs into the weights of the plan. |
| 8 to 13 | Rotation | Lock **Jaylen Brown** to **Out** and refresh. Then set him to **Free** and refresh again. | The genetic algorithm plans 240 minutes under every limit. Without Brown, the win chance falls from 63% to 60%. |
| 13 to 15 | Strategy, Goals | Move the first slider to the right end, to **32 minutes of rest**. Press **Make them agree**. | The coach compares what this game can give: 1.6 points of win chance, 32 minutes of rest for the key players or 16 minutes for the young ones. The best plan changes with his answer. In our test, other goals chose another plan for all 30 teams. |
| 15 to 17 | Substitutions | Press **Play**. Change the context to **Need passing**. Open **Why this plan**. | The starters open, rest around the end of a quarter and come back. Most of the players with the most minutes finish the game, as with real coaches. The Markov decision process then changes this order when the game context pays for it. |
| 17 to 20 | Last quarter | Leave the point at 6 minutes and +20. Then choose the Houston game in **Show a game**. | The Markov decision process says when the starters can rest. Before this game, Boston spent 250 starter minutes after the rule said rest, and no result turned. In all the games of 2025-26, the careful rule said rest 1,252 times, and 1 result turned. |
| 20 to 22 | Next games | Tick **Brown** and **White**. | The best night for both is the easy game against Chicago. The chance to win 3 of 5 is 69.7%, against 70.9% when nobody rests. The worst nights give 69.6%, so the app says that the nights are close to a tie. Who rests matters more than when. |
| 22 to 24 | Trades | Send Sam Hauser and receive Bam Adebayo. Then choose the LA Clippers and find a trade. | The app says no: Boston gains 0.79 points and Miami loses 0.75, so they would refuse. With the Clippers, 1 swap helps both teams. Say that real trades did not prove the estimate. |
| 24 to 28 | Models | Open **Who wins**. Open **Game result**, then **Checks**. Open **Decisions**, then **Policies**. | Read the next section. |
| 28 to 30 | Season | Click the bar of the Miami game, the first one after the replay point. | Powell came back and played 35 minutes: the rule wrongly leaves out a rotation player about once every 4 games, and for your own team the lock **Can play** corrects it. Boston won 98 to 96. The plan and the coach share 4 of the 5 starters: Brown, White, Queta and Hauser. |

## The evidence

- **No leakage.** 3 of 3 leakage tests pass.
- **No overfitting.** The learning curves meet: an error of 10.70 on the train rows and 10.93 on the validation season.
- **The search works.** The genetic algorithm finds the exact best plan in all of the 116 plans. On 299 other plans, the solver CP-SAT finds a better plan in 5, by 0.46% at most.
- **The settings are stable.** We changed each setting that we chose by hand. On average, no change moves more than 8 of the 240 minutes.

## Questions to expect

| Question | Answer |
|---|---|
| Is the plan better than the coach? | We cannot say that. With the same players, the difference is +0.7 production for each game, and the 95% interval is -0.5 to 2.1. |
| Which simple rule beats the plan? | "Best 5 play most" is level with it: the difference is -0.4, with an interval of -2.4 to 1.2. The rule uses our starters. With starters chosen by production alone, it wins by 3.2. The test does not see that players get tired, so it favours that rule. |
| What is the weakest point? | Late absences. The report of the day before misses some, and 11% of the planned minutes go to players who do not play. It was 13% before the rule for the players who missed 2 games. |
| Does the win model count a missing star correctly? | Not enough. We found it with real games, and we know the cause and a repair: a separate input for the missing players lowers the error in each of the 5 seasons that we tested. It is not in the app yet, because it changes the database and every number. |
| Why linear models? | They show their reasons. The margin error on the test season is 11.34 points, against 11.72 for the best simple rule. |
| Is the win model the best one that you have? | For the winner alone, the methods are level. The app is right in 68.0% of the games, Elo in 67.8%, our logistic regression in 67.2% and the random forest in 68.8%. We chose before we saw the test season. The plan needs a margin, and only the linear model gives one. |
| Can we trust a win chance of 63%? | Yes, as a chance. We put the 1,230 games of the test season in groups of 10 points. Between 60% and 70%, the model said 65% on average and the home team won 67%. The mean difference over all the groups is 3.9 points. One game can still go either way. |
| Why do the pages of the 2 teams of a game not add up to 100%? | The win model alone does: 100% in the 29 games that we checked. The Game plan page adds the effect of the plan of your own team, and it assumes that the opponent plays its usual rotation. So the 2 pages can add up to 101% or 102%. |
| Did you use the test season to choose anything? | Not for the models, the settings of the plan or the rule for absent players. There is 1 exception, and it is not about basketball: we chose the settings of the local search on 20 of the 60 test games, by the distance to the exact best plan. |
| Does the plan raise the win chance? | Only a little. The plan keeps each player near his usual minutes. The win chance moves more with who can play. |
| Why a genetic algorithm and not CP-SAT? | CP-SAT is exact and faster: 0.02 seconds against 0.80. The plans are the same in practice. The genetic algorithm needs no solver library, accepts any score and shows its search in the app. |
| What does the substitution MDP add? | A realistic order that reacts to the game, and not more production. Its value is only 0.04% above a fixed order. The plan already fixes the minutes, so only 7% of the states have a choice. The reward also pays for the usual order: without this bonus the gain is 0.21%. |
| Is the substitution order realistic? | We rebuilt the real lineups from the play-by-play. With the real minutes of 143 games of 2024-25, 73% of the players are in their real block. With our first settings it was 56%. All 5 players change at once in 1% of the blocks, and in 3% for the real coaches. |
| Why do you fix the minutes before the order? | The minutes decide almost all the value. Both together are too large to solve exactly: 1 quarter with 10 players and blocks of 2 minutes has more than 6 million states. |
| Is the AHP a decision algorithm? | It is a method to choose between plans with more than 1 goal. The genetic algorithm makes 8 plans, and the AHP ranks them with the answers of the coach. It also checks that the answers agree with each other. |
| How do you know that resting is safe, if the starters stayed in those real games? | The count alone does not prove it. So the model adds the cost: 1 more starter than the opponent is worth 0.28 points in 2 minutes. With this cost, the careful rule saves 4.9 starter minutes a game for 0.02 points of win chance. With 2 times the cost, it saves 3.8. |
| Why not a fixed lead of 20 points? | The rule is better on both sides: 27.5 starter minutes against 28.5, and a win chance of 50.16% against 50.15%. A fixed lead waits too long at the end of the game. |
| Why do you measure the starters in the first quarter? | In the last quarter, coaches rest their starters because the game is already won. The comparison then says that starters are worth nothing, which is wrong. |
| Do real trades prove the trade page? | No. In 188 cases, the sign is right 49% of the time. The real changes are about 4.4 points, mostly luck, and our predicted ones are 0.3. The page says so. |
| How do you know that the settings are right? | Some have no true value in the data. The Settings view shows what changes with other values. |

Read [DECISION_EVALUATION.md](DECISION_EVALUATION.md) and [MODELS.md](MODELS.md) for the details.
