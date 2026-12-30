# Show the app in 30 minutes

This guide gives an order for the demo, with the numbers that each screen shows. The demo has no slides, so the app tells the story. The numbers come from the active models of 28 December 2026: train the models again, and small differences are possible.

## The story

Boston has played 51 games. The next game is at home against Miami, on 6 February 2026. The coach must choose who plays, how long and in what order. The app knows only what the coach knew on that day.

## Before the demo

1. Start the services: `docker compose up -d`
2. Open http://localhost:4173 and check that the 4 services are **Online** and the 2 models are **Trained**.
3. Choose **Boston Celtics** and move the slider to **51** games played.
4. Open **Season**, then **Prediction errors**. The first time takes about 6 seconds, and later it is instant.
5. Close the browser tab and open a new one. This clears the plans that you tried.

## The order

| Minutes | Screen | What to do | What to say |
|---|---|---|---|
| 0 to 2 | Home | Show the replay point. | Everything after the replay point is hidden, so the app cannot see the future. |
| 2 to 5 | Predictions | Show the win chance and its reasons. Open the players of both teams. | Linear regression gives Boston 63%. Ridge regression predicts each player, with an 80% range. Tatum is out on the injury report. |
| 5 to 8 | Game plan, Matchup | Read "What this game needs". | Miami passes better: 29.8 assists against 24.8. The AHP turns this need into the weights of the plan. |
| 8 to 13 | Rotation | Lock **Jaylen Brown** to **Out** and refresh. Then set him to **Free**. | The genetic algorithm plans 240 minutes under every limit. Without Brown, the win chance falls from 64% to about 60% to 61%. |
| 13 to 15 | Strategy | Change the priorities. Press **Plan again** on the same tab. | The priorities belong to the coach. The algorithm does not choose them. |
| 15 to 18 | Substitutions | Press **Play**. Change the context to **Need passing**. Open **Why this plan**. | The Markov decision process chooses who is on court in each block of 4 minutes. |
| 18 to 20 | Next games | Show the 3 ways to spend the minutes. | The ways are a tie here: 71.9% against 71.7%. The app says so and does not invent an advantage. |
| 20 to 22 | Trades | Send Sam Hauser and receive Bam Adebayo. | The plan runs before and after. The plan score goes from 207.6 to 220.3. |
| 22 to 28 | Models | Open **Game result**, then **Checks**. Open **Decisions**, then **Settings**. | Read the next section. |
| 28 to 30 | Season | Click the bar of the Miami game, the first one after the replay point. | Boston won 98 to 96. The plan and the coach share 4 of the 5 starters: Brown, White, Queta and Hauser. |

## The evidence

- **No leakage.** 3 of 3 leakage tests pass.
- **No overfitting.** The learning curves meet: an error of 10.79 on the train rows and 10.96 on the validation season.
- **The search works.** With the default rotation, the genetic algorithm is less than 0.01% below the exact best plan.
- **The settings are stable.** We changed each setting that we chose by hand. On average, no change moves more than 7 of the 240 minutes.

## Questions to expect

| Question | Answer |
|---|---|
| Is the plan better than the coach? | We cannot say that. With the same players, the difference is +0.8 production for each game, and the 95% interval is -0.5 to 2.1. |
| Which simple rule beats the plan? | "Best 5 play most", by 3.2. The test does not see that players get tired, so it favours that rule. |
| What is the weakest point? | Late absences. The report of the day before misses some, and 13% of the planned minutes go to players who do not play. |
| Why linear models? | They show their reasons. The margin error on the test season is 11.46 points, against 11.72 for the best simple rule. |
| Is the win model the best one that you have? | For the winner alone, no. The app is right in 66.9% of the games, Elo in 67.8% and our logistic regression in 67.2%. The plan needs a margin, and those 2 give only a chance. |
| Does the plan raise the win chance? | Only a little. The plan keeps each player near his usual minutes. The win chance moves more with who can play. |
| How do you know that the settings are right? | Some have no true value in the data. The Settings view shows what changes with other values. |

Read [DECISION_EVALUATION.md](DECISION_EVALUATION.md) and [MODELS.md](MODELS.md) for the details.
