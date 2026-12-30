# Show the app in 30 minutes

This guide gives an order for the demo, with the numbers that each screen shows. The demo has no slides, so the app tells the story. The numbers come from the active models of 30 December 2026: train the models again, and small differences are possible.

## The story

Boston has played 51 games. The next game is at home against Miami, on 6 February 2026. The coach must choose who plays, how long, in what order and when the best players rest. The app knows only what the coach knew on that day.

## Before the demo

1. Start the services: `docker compose up -d`
2. Open http://localhost:4173 and check that the bottom of the page says **All systems ready**.
3. Choose **Boston Celtics** and move the slider to **51** games played.
4. Open **Season**, then **Was the app right?**. The first time takes about 6 seconds, and later it is instant.
5. Open **Game sheet** and wait until all its parts are there. The app then keeps the backup plans.
6. Open **Trades**, choose **Search every team** and search. It takes about 2 minutes the first time. The app then keeps the answers.
7. Close the browser tab and open a new one. This clears the plans that you tried.

Do not run a study or the evaluation during the demo. They use most of the processor, and each answer then takes 3 to 6 times as long.

## The order

| Minutes | Screen | What to do | What to say |
|---|---|---|---|
| 0 to 2 | Home | Read the first line, then **Who is missing**. | The coach opens the app and knows the next game, the chance and who is out. The app only knows what was known on that day, so it cannot see the future. |
| 2 to 5 | Predictions | Show **Who wins, and why**. Open the players of both teams. | A linear regression gives Boston 63%. The strongest reason is the results of this season and the last, with 2.7 points. A ridge regression predicts each player, and 8 results in 10 land in the range below the number. Tatum is out on the injury report. Norman Powell of Miami is not on it, but he missed 3 games, so the app counts him as absent. |
| 5 to 7 | Game plan, Matchup | Read **What to work on**. | Miami is stronger on the boards and passes better. The analytic hierarchy process turns these needs into the weights of the plan. |
| 7 to 11 | Rotation | Set **Neemias Queta** to **Out** and press **Update the plan**. Go back to the recommended plan. Then do the same with **Jaylen Brown**. | The genetic algorithm plans 240 minutes under every limit. The chance falls from 64% to 60% without Queta, and to 57% without Brown. The app shows who gets the minutes. |
| 11 to 14 | Strategy | Move the first line to the right end. The app says that the answers contradict each other. Press **Fix them for me**. | The coach says what matters tonight, 2 things at a time. When rest matters most, the best plan changes: the key players together play 16 minutes less, for 0.4 points of win chance. In our test, other goals chose another plan for all 30 teams. |
| 14 to 16 | Substitutions | Press **Next change** a few times. Choose **We need passing**. Open **Why this plan**. | The list says who goes in, who comes out and when. A Markov decision process makes the order. With another need, 4 of the 12 parts of the game change, and everybody keeps his minutes. |
| 16 to 19 | Last quarter | Read the advice for 6 minutes left and a lead of 20. Then choose the Houston game in **Show a game**. | A second Markov decision process says when the starters can rest. Against Houston they could rest with 8 minutes left, and they still played 26 minutes in total. In all the games of 2025-26, the careful rule said rest 1,252 times, and 1 result turned. |
| 19 to 21 | Next games | Tick **Brown** and **White**. | The app rests both against Chicago, the easiest game. The chance to win 3 of 5 is 68%, 4 points less than when nobody rests. It also says that the other nights are about as good: who rests matters more than when. |
| 21 to 22 | Game sheet | Press **Print or save as PDF**. | The coach takes 1 page to the bench: the starters, the minutes, each substitution, when to rest the starters and what to do if a player drops out. |
| 22 to 24 | Trades | Choose **Search every team** and search. | Only 4 of the 29 teams have a swap that helps both sides. The first one is Brown and Hugo Gonzalez for Kawhi Leonard, of the LA Clippers. The gain is small. Say that real trades did not prove the estimate, as the page says. |
| 24 to 28 | Trust | Read the 4 answers and **What the app does not know**. Open **Predictions**, **Game result**, then **Is it sound?**. Open **Decisions**. | Read the next section. |
| 28 to 30 | Season, Look back | Click the bar of the Miami game, the first one after the current day, and go to the day after it. Then press **Look back** on that game. | Boston won 98 to 96, and the app gave it 63%. The plan and the coach agree on 191 of 240 minutes. The largest difference is Nikola Vucevic: it was his first game after a trade, so the plan did not have him. Before that game, the coach can press **Add a player who just joined** in Rotation: the plan then gives him 28 minutes, and he really played 28. This is 1 game and not a proof. Norman Powell of Miami came back, although he had missed 3 games: the rule for absent players is wrong about once every 4 games. The coach can correct it for his own team with **Can play**. |

## The evidence

- **No leakage.** 3 of 3 leakage tests pass.
- **No overfitting.** The learning curves meet: an error of 10.60 on the train rows and 10.80 on the validation season.
- **The search works.** The genetic algorithm finds the exact best plan in all of the 116 plans. On 299 other plans, the solver CP-SAT finds a better plan in 5, by 0.46% at most.
- **The settings are stable.** We changed each setting that we chose by hand. On average, no change moves more than 8 of the 240 minutes.

## Questions to expect

| Question | Answer |
|---|---|
| Is the plan better than the coach? | We cannot say that. With the same players, the difference is +0.7 production for each game, and the 95% interval is -0.5 to 2.1. |
| Which simple rule beats the plan? | "Best 5 play most" is level with it: the difference is -0.4, with an interval of -2.4 to 1.2. The rule uses our starters. With starters chosen by production alone, it wins by 3.2. The test does not see that players get tired, so it favours that rule. |
| What is the weakest point? | Late absences. The report of the day before misses some, and 11% of the planned minutes go to players who do not play. It was 13% before the rule for the players who missed 2 games. |
| Does the win model count a missing star correctly? | Better than before, but still not enough. We found the fault with real games. A separate input for the missing players lowers the error in each of the 5 seasons that we tested, and it is now in the model. In 98 games of 2025-26 without the best player, the model predicts a loss of 2.0 points (0.9 before). The teams lost 4.5, with a 95% interval of 1.7 to 7.5. |
| Why linear models? | They show their reasons. The margin error on the test season is 11.26 points, against 11.72 for the best simple rule. |
| Is the win model the best one that you have? | For the winner alone, the methods are level. The app is right in 68.5% of the games, Elo in 67.8%, our logistic regression in 67.2% and the random forest in 68.8%. We chose before we saw the test season. The plan needs a margin, and only the linear model gives one. |
| Can we trust a win chance of 63%? | Yes, as a chance. We put the 1,230 games of the test season in groups of 10 points. Between 60% and 70%, the model said 65% on average and the home team won 68%. The mean difference over all the groups is 3.5 points. One game can still go either way. |
| Why do the pages of the 2 teams of a game not add up to exactly 100%? | The win model alone does. The Game plan page adds what the plan of your own team gains, and it assumes that the opponent plays its usual rotation. In 29 random games, the 2 pages add up to 99.6% to 100.8%. |
| Did you use the test season to choose anything? | Not for the models, the settings of the plan or the rule for absent players. There is 1 exception, and it is not about basketball: we chose the settings of the local search on 20 of the 60 test games, by the distance to the exact best plan. |
| Does the plan raise the win chance? | Not clearly. In 60 real games it is 0.5 points better than equal minutes. Against the usual rotation it is about the same (+0.1). The plan keeps each player near his usual minutes. The win chance moves more with who can play. |
| Why a genetic algorithm and not CP-SAT? | CP-SAT is exact and faster: 0.02 seconds against 0.80. The plans are the same in practice. The genetic algorithm needs no solver library, accepts any score and shows its search in the app. |
| Is the genetic algorithm better than the simpler search methods? | Yes, with the same number of tested plans. On 60 real problems of 2025-26 it finds the best plan in all 60. Local search with restarts finds 85%, simulated annealing 55% and tabu search 3%. The local search inside our algorithm gives most of the quality, and the evolution saves 46% of the tested plans. An exact method is still faster for this score. |
| Why do you not learn the rest rule with Q-learning? | We tried. It finds nearly the same rule, but only after about 1 million simulated games, from the same model that the exact solution uses. With the 49,332 real moves alone, it saves 0.9 starter minutes for each game, and the exact rule saves 5.0. Coaches almost never rest the starters in a close game, so the data does not show what would happen. |
| Where is the unsupervised learning, and what is it for? | K-means groups 1,814 player seasons in 3 roles, with no labels: creators, outside shooters and interior bigs. The coach sees the role next to each player. The groups overlap: the silhouette is 0.265, against 0.177 for random data. We also tested if the roles help to predict who gets the minutes of a missing player. They do not, so no decision uses them. |
| Did you compare other families of models? | 12 families for the margin, each scored on 4 seasons that it never saw. None beats the linear regression. Trees and ensembles fit the train games better and the new games worse. |
| What does the substitution MDP add? | A realistic order that reacts to the game, and not more production. Its value is only 0.04% above a fixed order. The plan already fixes the minutes, so only 7% of the states have a choice. The reward also pays for the usual order: without this bonus the gain is 0.21%. |
| Is the substitution order realistic? | We rebuilt the real lineups from the play-by-play. With the real minutes of 143 games of 2024-25, 73% of the players are in their real block. With our first settings it was 56%. All 5 players change at once in 1% of the blocks, and in 3% for the real coaches. |
| Why do you fix the minutes before the order? | The minutes decide almost all the value. Both together are too large to solve exactly: 1 quarter with 10 players and blocks of 2 minutes has more than 6 million states. |
| Is the AHP a decision algorithm? | It is a method to choose between plans with more than 1 goal. The genetic algorithm makes 8 plans, and the AHP ranks them with the answers of the coach. It also checks that the answers agree with each other. |
| How do you know that resting is safe, if the starters stayed in those real games? | The count alone does not prove it. So the model adds the cost: 1 more starter than the opponent is worth 0.28 points in 2 minutes. With this cost, the careful rule saves 4.9 starter minutes a game for 0.02 points of win chance. With 2 times the cost, it saves 3.8. |
| Why not a fixed lead of 20 points? | The rule is better on both sides: 27.5 starter minutes against 28.5, and a win chance of 50.16% against 50.15%. A fixed lead waits too long at the end of the game. |
| Why do you measure the starters in the first quarter? | In the last quarter, coaches rest their starters because the game is already won. The comparison then says that starters are worth nothing, which is wrong. |
| Do real trades prove the trade page? | No. In 188 cases, the sign is right 49% of the time. The real changes are about 4.4 points, mostly luck, and our predicted ones are 0.13. The page says so. |
| How do you know that the settings are right? | Some have no true value in the data. The Settings view shows what changes with other values. |

Read [DECISION_EVALUATION.md](DECISION_EVALUATION.md) and [MODELS.md](MODELS.md) for the details.
