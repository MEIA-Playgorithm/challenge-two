# Show the app in 30 minutes

This guide gives an order for the demo, with the numbers that each screen shows. The demo has no slides, so the app tells the story. The numbers come from the active models of 31 December 2026: train the models again, and small differences are possible.

## The story

Boston has played 51 games. The next game is at home against Miami, on 6 February 2026. The coach must choose who plays, how long, in what order and when the best players rest. The app knows only what the coach knew on that day.

## Before the demo

The steps use the main app, at http://localhost:4173.

1. Start the services and open the app.
2. Choose **Boston Celtics**. Open the button with the date, and go to the game of 6 February against the Heat.
3. Open **Season**, then **Was the app right?**. The first time takes some seconds, and later it is instant.
4. Open **Sheet** and wait until all its parts are there. The app then keeps the backup plans.
5. Open **Trades** and press **Search all 29 teams**. It takes about 2 minutes the first time. The app then keeps the answers.
6. Close the browser tab and open a new one. This clears the plans that you tried.

Do not run a study or the evaluation during the demo. They use most of the processor, and each answer then takes 3 to 6 times as long.

## The order

| Minutes | Screen | What to do | What to say |
|---|---|---|---|
| 0 to 2 | Home | Read the chance, then **Out or in doubt**. | The coach opens the app and knows the next game, the chance and who is out. The app only knows what was known on that day, so it cannot see the future. |
| 2 to 5 | Predict | Show **Who wins, and why**. Open the players of both teams. | A linear regression gives Boston 67% with the usual minutes, and 69% with the recommended plan. The strongest reason is the players who can play tonight, with 3.9 points. A ridge regression predicts each player, and 8 results in 10 land in the range below the number. Tatum is out on the injury report. Boucher is not on it, but he missed 3 games, and a classifier gives him a 27% chance to play. So the app does not count on him. |
| 5 to 7 | Plan, Matchup | Read **Who makes the difference**. | Each player has a value in points of margin. The bars show who gives Boston the 3.9 points. Miami passes better, so the page says what to work on. |
| 7 to 11 | Plan, Rotation | Set **Neemias Queta** to **Out** and update the plan. Go back to the recommended plan. Then do the same with **Jaylen Brown**. | The genetic algorithm plans 240 minutes under every limit. The chance falls from 69% to 66% without Queta, and to 63% without Brown. The app shows who gets the minutes. |
| 11 to 14 | Plan, Strategy | Choose **Rest my key players**, then open **Set it exactly**. | The coach says what matters tonight. When rest matters most, another plan is the best one: the key players together play 36 minutes less, and the chance falls from 69% to 64%. In our test, other goals chose another plan for 29 of 30 teams. |
| 14 to 16 | Plan, Substitutions | Press **Next change** a few times. Open **What if?** and choose **We need passing**. | The list says who goes in, who comes out and when. A Markov decision process makes the order. With another need, 4 of the 12 parts of the game change, and everybody keeps his minutes. |
| 16 to 19 | Plan, Last quarter | Read the advice for 6 minutes left and a lead of 20. Then choose the Houston game in **Choose a game**. | A second Markov decision process says when the starters can rest. Against Houston they still played 26 minutes in total after the app said rest. In all the games of 2025-26, the careful rule said rest 1,252 times, and 1 result turned. |
| 19 to 21 | Plan, Next games | Tick **Brown** and **White**. | The app rests Brown against Chicago, the easiest game, and White tonight. The chance to win 3 of 5 falls from 71% to 67%. The page says that the other nights are about as good: who rests matters more than when. |
| 21 to 22 | Sheet | Press **Print or save as PDF**. | The coach takes 1 page to the bench: the starters, the minutes, each substitution, when to rest the starters and what to do if a player drops out. |
| 22 to 24 | Trades | Press **Search all 29 teams**. | No swap makes a clear difference: the best ones change an average game by less than half a point. The page says that the best move is to keep the team, and shows 4 ideas that are no better than no trade. An honest no is also an answer. |
| 24 to 28 | Trust | Read the 4 answers and **What the app does not know**. Open **Predictions**, then **Decisions**. | Read the next section. |
| 28 to 30 | Home | Press **Play this game**, then **Look back**. | Boston won 98 to 96, and the app gave it 67% with the usual minutes. The plan and the coach agree on 200 of 240 minutes. The largest difference is Nikola Vucevic: it was his first game after a trade, so the plan did not have him. The coach can add him with **Add a player who just joined** in Rotation. He really played 28 minutes. This is 1 game and not a proof. |

## The evidence

- **No leakage.** 3 of 3 leakage tests pass.
- **No overfitting.** The learning curves meet: an error of 10.49 on the train rows and 10.84 on the validation season.
- **No look at the future.** We erased the results of 12 random days and later, and built the inputs again. The inputs of 3,271 players and 94 games stayed the same.
- **The search works.** The genetic algorithm finds the exact best plan in 112 of 116 plans, and the worst one is 0.33% below. On 283 other plans, the solver CP-SAT finds a better plan in 3, by 0.11% at most.
- **The settings are stable.** We changed each setting that we chose by hand. On average, no change moves more than 10 of the 240 minutes.
- **It holds in other seasons.** The win model beats the simple rule in each of the 5 seasons from 2021-22, and the plan beats equal minutes in each one that we tested.

## Questions to expect

| Question | Answer |
|---|---|
| Is the plan better than the coach? | On paper, yes, when both know who plays. In 51 close games of 2025-26 the plan is 3.3 production ahead, with an interval of 1.2 to 5.4. In all 270 games it is 6.4, but there the coach also rests his stars when a game is decided. The test does not see that players get tired. So we do not say that the plan wins more games. With only the news of the day before, the coach is clearly better, because he knows who plays. |
| Which simple rule beats the plan? | None clearly. "Best 5 play most" is the hardest one. With our starters the plan is 3.3 ahead. With starters chosen by production alone, the difference is 0.5, with an interval of -0.8 to 2.0. The test does not see that players get tired, so it favours that rule. |
| What is the weakest point? | Late absences. The app has a model for the chance that a player plays, and still 6.1% of the planned minutes go to players who do not play. |
| Does the win model count a missing star correctly? | Not enough. In 256 games without the best player, from 2021-22 to 2024-25, the model predicts a loss of 2.0 points. The teams lost 3.4, with a 95% interval of 1.8 to 5.0. The page says that the real cost can be higher. |
| Why linear models? | They show their reasons, and no other family is clearly better. The margin error on the test season is 11.17 points, against 11.72 for the best simple rule. |
| Is the win model the best one that you have? | For the winner alone, the methods are close. The app is right in 69.5% of the games, Elo in 67.8% and our elastic net classifier in 68.1%. We chose this model before we saw the test season. The plan needs a margin, and the linear model gives one. |
| Can we trust a win chance of 67%? | Yes, as a chance. We put the 1,230 games of the test season in groups of 10 points. Between 60% and 70%, the model said 65% on average and the home team won 67%. The mean difference over all the groups is 3.3 points. This is the chance with the usual minutes. The gain of a plan, such as 67% to 69%, is a value of the model, and no real game can test it. |
| Why do the pages of the 2 teams of a game not add up to exactly 100%? | The win model alone does. The Game plan page adds what the plan of your own team gains, and it assumes that the opponent plays its usual minutes. In 29 random games, the 2 pages add up to 104.9% on average, and 110.8% at most. |
| Did you use the test season to choose anything? | Not to choose. But the last player models were scored on it 2 times, so for them it is not a clean test. The seasons before it say the same. There is also 1 exception, and it is not about basketball: we chose the settings of the local search on 20 of the 60 test games, by the distance to the exact best plan. |
| Does the plan raise the win chance? | In the model, yes: 3.7 points more than equal minutes and 1.8 more than the usual rotation, over 60 games. The real plus-minus of the planned minutes is 0.44 points better, but its interval holds 0. So it is not a proof. |
| Why a genetic algorithm and not CP-SAT? | CP-SAT is exact and faster: 0.01 seconds against 0.34. The plans are the same in practice. The genetic algorithm needs no solver library, accepts any score and shows its search in the app. We looked for a case where it beats the solver, and we did not find one. |
| Is the genetic algorithm better than the simpler search methods? | It needs fewer tested plans. On 60 real problems of 2025-26 it finds the best plan in 58, and with the same number of plans no other method finds more than 10. With 10 times more plans, a local search with restarts finds all 60. The evolution saves two thirds of the tested plans. |
| Why do you not learn the rest rule with Q-learning? | We tried. It finds nearly the same rule, but only after about 1 million simulated games, from the same model that the exact solution uses. With the 49,332 real moves alone, it saves 0.9 starter minutes for each game, and the exact rule saves 5.0. Coaches almost never rest the starters in a close game, so the data does not show what would happen. |
| Where is the unsupervised learning, and what is it for? | K-means groups 1,814 player seasons in 3 roles, with no labels: creators, outside shooters and interior bigs. The coach sees the role next to each player. The groups overlap: the silhouette is 0.265, against 0.177 for random data. We also tested if the roles help to predict who gets the minutes of a missing player. They do not, so no decision uses them. |
| Did you compare other families of models? | 12 families for the margin, each scored on 4 seasons that it never saw. None clearly beats the linear regression. Trees and ensembles fit the train games better and the new games worse. |
| What does the substitution MDP add? | A realistic order that reacts to the game, and not more production. Its value is only 0.06% above a fixed order. The plan already fixes the minutes, so only 9% of the states have a choice. The reward also pays for the usual order: without this bonus the gain is 0.24%. |
| Is the substitution order realistic? | We rebuilt the real lineups from the play-by-play. With the real minutes of 143 games of 2024-25, 73% of the players are in their real block. With our first settings it was 56%. All 5 players change at once in 1% of the blocks, and in 3% for the real coaches. |
| Why do you fix the minutes before the order? | The minutes decide almost all the value. Both together are too large to solve exactly: 1 quarter with 10 players and blocks of 2 minutes has more than 6 million states. |
| Is the AHP a decision algorithm? | It is a method to choose between plans with more than 1 goal. The genetic algorithm makes 8 plans, and the AHP ranks them with the answers of the coach. It also checks that the answers agree with each other. |
| How do you know that resting is safe, if the starters stayed in those real games? | The count alone does not prove it. So the model adds the cost: 1 more starter than the opponent is worth 0.28 points in 2 minutes. With this cost, the careful rule saves 4.9 starter minutes a game for 0.02 points of win chance. With 2 times the cost, it saves 3.8. |
| Why not a fixed lead of 20 points? | The rule is better on both sides: 27.5 starter minutes against 28.5, and a win chance of 50.16% against 50.15%. A fixed lead waits too long at the end of the game. |
| Why do you measure the starters in the first quarter? | In the last quarter, coaches rest their starters because the game is already won. The comparison then says that starters are worth nothing, which is wrong. |
| Do real trades prove the trade page? | Only a little. In 188 real moves, the estimate and the real change go together (correlation 0.20, with an interval of 0.06 to 0.31), but the sign is right only 53% of the time. The page says so. |
| How do you know that the settings are right? | Some have no true value in the data. The Settings view shows what changes with other values. |

Read [DECISION_EVALUATION.md](DECISION_EVALUATION.md) and [MODELS.md](MODELS.md) for the details.
