# Do some team mates play better together?

The plan adds up the value of each player. A coach may say that 2 players are worth more together than apart. This study tests that, with the real lineups of 6,577 games from 2019-20 to 2024-25. It asks 2 questions:

1. Who does the coach keep together? We answer with association rules.
2. Is a pair worth more than its 2 players? We answer with a ridge regression on the points.

**The answer.** Coaches have clear habits, and the habits stay. But we found no value of a pair beyond its 2 players. So the plan stays a sum of players, and the app has no page about pairs.

## The data

A stint is a part of a game in which the same 10 players are on court. We rebuilt 190,382 stints from the play-by-play. We use 25,629 of 28,212 quarters. In the other quarters, the substitutions in the source do not give 5 players for each team.

## Which players share the court

A basket is 1 minute of a team. Its items are the 5 players on court and the ones who sit. The Apriori algorithm finds the items that appear together often. A rule needs 10% of the minutes of the team (support) and must be right in 60% of them (confidence).

**Lift against chance.** 2 players with many minutes share the court often, even with no habit. So we compare each rule with a random order of lineups in which each player keeps his minutes.

We mined the rules in the first 41 games of each team and tested them in the rest of the season:

| Rules with 2 players, lift from 1.1 | First half | Second half (95% interval) |
|---|---|---|
| Confidence | 75.2% | 68.1% (67.1% to 69.1%) |
| Lift against chance | 1.36 | 1.25 (1.23 to 1.27) |
| Still above chance | | 82.1% (79.7% to 84.3%) |

- **The rules help to predict the coach.** How often is a player on court while a certain team mate sits? The rule is wrong by 11.3 points of percent. The usual minutes of the player are wrong by 15.4.
- **A longer rule promises too much.** A second condition adds 13.6 points of confidence in the first half, and 6.9 in the second.
- **The test season says the same.** In 2025-26, 82.8% of the rules stay above chance (77.6% to 87.3%).

## What a pair is worth

The model gives each player a value and each pair a small extra value. Both shrink to 0 when there are few minutes. We tried 18 settings on rolling seasons.

| Test | Result |
|---|---|
| Gain of the pairs in the variance explained | 0.6 points of percent (-0.3 to 1.5) |
| Pairs in a random order | As good or better in 75% of the tries |
| Best estimate of the spread of the pair values | 0 points in 48 minutes, at most 0.40 |
| Test season 2025-26, 1 run | Gain 1.5 points of percent (-0.7 to 3.7), spread at most 0.76 |

For comparison, the spread between players is 2.3 points in 48 minutes.

**Could the study miss a real effect?** We hid pair values of a known size in the real schedule and looked for them 100 times:

| Hidden spread, in points for 48 minutes | Found |
|---|---|
| 0 | 4% (false finds) |
| 0.5 | 16% |
| 1.0 | 76% |
| 1.5 or more | 100% |

So an effect of 1.5 points is not there. An effect below 0.5 points could exist, and this data cannot show it.

## What it means for the project

- **The sum of players is a fair model of a plan.** We wanted a test of this assumption, and it passes.
- **It takes away 1 argument for the genetic algorithm.** With strong pair values, an exact solver gets slow and the genetic algorithm does not ([SEARCH_METHODS.md](SEARCH_METHODS.md)). The real pair values are close to 0, so this case does not happen here.
- **A habit is not advice.** The rules say what the coach does, and he knows it already.

## Run it

Run each part from the repository root. Each part takes 1 to 3 minutes and never replaces an old result:

```
python scripts/study_pairs.py rules reports/pairs_new
python scripts/study_pairs.py effects reports/pairs_new
python scripts/study_pairs.py power reports/pairs_new
python scripts/study_pairs.py test reports/pairs_new
```

The results are in `reports/pairs/`.
