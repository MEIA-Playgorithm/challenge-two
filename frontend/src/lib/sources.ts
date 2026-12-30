// Where every number from a model comes from. A value on screen that a model produced carries one of
// these as a tooltip, so a coach or a grader can trace it back to its model and its inputs.
export const SOURCES = {
  win: {
    title: "Game result model",
    text: "Linear regression (AAUTIA) on the margins of both teams, rest days and the gap in team production of their usual rotations, with the injury report before 00:00 ET of game day. The win chance is the chance that the predicted margin, with the spread of the validation errors, is above 0.",
  },
  winPlan: {
    title: "Game result model + your plan",
    text: "Your plan moves the predicted margin. The model learned how many points one unit of team production is worth (the production weight). The app multiplies it by what your plan produces over the usual rotation: the 10 available players with the most recent minutes. It always counts standard production, so your priorities cannot raise the win chance by themselves.",
  },
  winHorizon: {
    title: "Game result model, as of the next game",
    text: "The genetic algorithm plans the game with the effort as the cap of every player, and the plan moves the predicted margin. Later games use the same players and forecasts as tonight, with the rest days of the schedule, so nothing after the replay point is read.",
  },
  availability: {
    title: "Chance to play rule",
    text: "A rule, not a model: a player listed Out or Doubtful on the official injury report does not play (0%). A player who is not on the report and missed the last 2 games or more does not play either. Every other listed player plays (100%). A coach lock wins.",
  },
  minutes: {
    title: "Player performance model",
    text: "Ridge regression (AAUTIA) on the player's earlier games. One model predicts his points, rebounds, assists and minutes.",
  },
  stats: {
    title: "Player performance model",
    text: "Ridge regression (AAUTIA) on the player's earlier games. A player with too few games this season for the model shows the averages of his last 10 games instead.",
  },
  range: {
    title: "Player performance model, 80% range",
    text: "The range around the prediction where the model expects the real value 8 times out of 10, from its validation errors.",
  },
  teamLine: {
    title: "Player performance model and chance to play rule",
    text: "Each player's predicted stats times his chance to play, summed and scaled so the minutes add up to 240. It shows production only: the win chance also reads the margin ratings, rest and home court, which is why it can favour the team with the smaller line.",
  },
  needs: {
    title: "Rules on the predictions",
    text: "The game read compares the predicted lines of both teams, the stats lost to injuries, the opponent's missing players and the win chance. Each finding becomes an AHP pair judgment.",
  },
  ahp: {
    title: "AHP, the coach's weights",
    text: "Analytic hierarchy process: the pair judgments become weights for points, rebounds and assists through the principal eigenvector. A consistency ratio under 0.1 is accepted.",
  },
  vpm: {
    title: "Value per minute",
    text: "Predicted production per predicted minute: points + 1.2 x rebounds + 1.5 x assists. Your priorities multiply each stat by 3 x its weight.",
  },
  plan: {
    title: "Genetic algorithm (PLNTDIA)",
    text: "The genetic algorithm of the decisions service picks 1 option per player: bench, play, or start in a slot, with minutes. Plan score: value per minute times minutes times position fit, minus a cost for straying from the predicted minutes, plus 5% of the predicted production of each starter and his starting-five coefficient.",
  },
  planMinutes: {
    title: "Game plan (PLNTDIA)",
    text: "Minutes from the genetic algorithm: 240 in total, 8 to 36 per player, at most 32 when he played the day before, 20 or more for a starter, and no more players than the rotation size you set.",
  },
  mdp: {
    title: "Substitution MDP (PLNTDIA)",
    text: "A Markov decision process for each quarter picks the five of each 4-minute block. Reward: the value of the 5 players in the game context, minus a cost for each player who comes on, plus a small bonus for keeping the usual order. The usual order gives the starters and the substitutes their blocks as real coaches do. A player loses 8% of his value for each block in a row that he played before in the quarter. The context stays the same with chance 0.6, or changes to one of the other 2.",
  },
  goals: {
    title: "AHP on the goals of the coach (PLNTDIA)",
    text: "Analytic hierarchy process: the coach compares 3 goals in pairs, and the geometric mean of each row gives the weights. The alternatives are up to 8 plans of the genetic algorithm, with other sizes of the rotation and other minute caps.",
  },
  closing: {
    title: "Last quarter MDP (PLNTDIA)",
    text: "A Markov decision process over the lead and the time left. Every 2 minutes the starters play or rest. The reward is the win, minus a small price for each minute of a starter. It learned how a lead moves, and what the starters are worth, from 4,117 real games of 2019-20 to 2023-24.",
  },
  closingCoach: {
    title: "Real coaches",
    text: "The mean number of starters on court in real games from 2019-20 to 2023-24 with nearly the same lead and time left, from the play-by-play.",
  },
  closingProof: {
    title: "Test on real games",
    text: "The rule read the score of every game of 2025-26, a season that it did not learn from. We looked at the first time in each game that it said rest, and at the final result.",
  },
  horizon: {
    title: "Next games MDP (PLNTDIA)",
    text: "A Markov decision process picks 1 effort for each game, the most minutes of a player: light 28, normal 32, push 36. Budget: 32 minutes per game, 64 over a back-to-back. The genetic algorithm plans each game at each effort. The reward is reaching the goal.",
  },
  rest: {
    title: "Game result model + a new plan without him",
    text: "The genetic algorithm plans each game with everybody and again without the player, with the same priorities. The cost is the difference between the 2 win chances. On real games, teams lose more margin than this model says when their best player is out, so read a cost as the least that he costs.",
  },
  restBest: {
    title: "Every allowed choice compared",
    text: "The app scores every way to give each chosen player 1 night, with at most 2 players on the same night, and keeps the one with the best chance of the goal. The games count as independent.",
  },
  goal: {
    title: "Chance of the goal",
    text: "Chance of at least k wins over the games, with the efforts of the strategy. The games count as independent.",
  },
  sim: {
    title: "Season simulation",
    text: "Plays the remaining games 10,000 times. Each season draws one strength shift for the team, because the model cannot know how good a team will be, and then the margin of every game from the game result model. Seed 42.",
  },
  errors: {
    title: "Prediction errors",
    text: "The predictions made before each played game, scored against what happened: log loss and Brier for the win chance, MAE for the player stats.",
  },
  metrics: {
    title: "Model evaluation",
    text: "Scores of the trained model on validation, test and later seasons, split by season so no game leaks.",
  },
  evaluation: {
    title: "Evaluation of the decisions",
    text: "The app planned real games from what was known the day before. The value is the real production per minute of each player times his minutes, with 10 more minutes at his predicted rate so a few real minutes do not decide. Interval: bootstrap over game days.",
  },
  trade: {
    title: "2 plans + game result model",
    text: "The genetic algorithm plans the minutes of each team before and after the trade, with everybody rested. The game result model turns the change of production into points, and each game left into a win chance. No trade counts as 0.",
  },
} as const;

export type SourceKey = keyof typeof SOURCES;
