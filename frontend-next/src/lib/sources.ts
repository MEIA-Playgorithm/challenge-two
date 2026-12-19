// Where every number from a model comes from. A value on screen that a model produced carries one of
// these as a tooltip, so a coach or a grader can trace it back to its model and its inputs.
// "Prototype" notes say what is invented here and what the real app reads.
export const SOURCES = {
  win: {
    title: "Game result model",
    text: "Logistic regression (AAUTIA) on the margin ratings of both teams, home court, rest days and the share of production listed Out on the injury report before 00:00 ET of game day. Prototype: mock coefficients.",
  },
  winPlan: {
    title: "Game result model + your plan",
    text: "The game result model, plus a push for how well the plan fits the matchup needs: 1 log odds per 25% more matchup value than the balanced plan. That lever is assumed, not fitted.",
  },
  winHorizon: {
    title: "Game result model, as of the next game",
    text: "Later games use the margin ratings frozen at the replay point, rest from the published schedule and no injury report, so no result after the replay point is read. Game 1 starts from your game plan's win chance.",
  },
  availability: {
    title: "Availability model",
    text: "Logistic regression (AAUTIA) on the official injury report status and recent minutes. The chance the player gets any minutes. Prototype: the report status sets the chance (Out 2%, Doubtful 22%, Questionable 55%, Probable 86%), else the share of the last 10 team games played.",
  },
  minutes: {
    title: "Minutes model",
    text: "Ridge regression (AAUTIA) on the player's recent minutes, starts and rest. Prototype: mock numbers.",
  },
  stats: {
    title: "Player stats model",
    text: "Ridge regression (AAUTIA) on the player's last games and his minutes. A player with fewer than 5 games shows his last-10 average instead. Prototype: 0.65 times the last-10 mean plus 0.35 times the season mean.",
  },
  range: {
    title: "Player stats model, 80% range",
    text: "In the real app, the 10th to 90th percentile of the model's validation errors around the prediction. Prototype: plus or minus 1.28 standard deviations of the last 10 games.",
  },
  teamLine: {
    title: "Player stats and availability models",
    text: "Each player's predicted stats times his chance to play, summed and scaled so the minutes add up to 240. It shows production only: the win chance also reads ratings, rest and home court.",
  },
  needs: {
    title: "Rules on the predictions",
    text: "The game read compares the predicted lines of both teams, the stats lost to injuries, the opponent's missing players and the win chance. Each finding becomes an AHP pair judgment (PLNTDIA).",
  },
  ahp: {
    title: "AHP (PLNTDIA)",
    text: "Analytic hierarchy process: the pair judgments become weights for points, rebounds and assists through the principal eigenvector. A consistency ratio under 0.1 is accepted.",
  },
  vpm: {
    title: "Value per minute",
    text: "Predicted points, rebounds and assists per minute (player stats and minutes models), each against the league rate, weighted by the coach priorities, times the chance to play (availability model).",
  },
  plan: {
    title: "Genetic algorithm + greedy check (PLNTDIA)",
    text: "The genetic algorithm of the decisions service picks 1 option per player (bench, play or start in a slot, with minutes). A greedy allocation warm-starts it (one chromosome of the first generation). Value: value per minute times minutes, 4% less for each extra 4 minutes.",
  },
  planMinutes: {
    title: "Game plan (PLNTDIA)",
    text: "Minutes from the plan solvers: 240 in total, 8 to 36 per player, 28 when tired, 20 or more for a starter, at most 10 over the predicted minutes, and the rotation size you set.",
  },
  mdp: {
    title: "Substitution MDP (PLNTDIA)",
    text: "A finite-horizon Markov decision process picks the five of each 4-minute block, solved exactly within each quarter (streaks reset at the breaks). It trades value on court against fatigue (8% per block in a row) and 0.15 per player who enters, while the game context changes as a Markov chain.",
  },
  horizon: {
    title: "3-game planner (PLNTDIA)",
    text: "A search over how to split the minute budget (32 a game per player, one split shared by the roster) across the games, with back-to-back limits. Each split plays the games with the plan solvers and keeps the highest chance of the goal; expected wins break ties.",
  },
  goal: {
    title: "Chance of the goal",
    text: "Chance of at least k wins over the games: the win chances combined by convolution, with one shared shift of team strength (sigma 0.35 log odds, as the season simulation).",
  },
  sim: {
    title: "Season simulation",
    text: "Plays the remaining games 10,000 times with the game result model's chances, plus one random shift of team strength per season. Seed 42.",
  },
  errors: {
    title: "Prediction errors",
    text: "The predictions made before each played game, scored against what happened: log loss and Brier for the win chance, MAE for the player stats.",
  },
  metrics: {
    title: "Model evaluation",
    text: "Scores of the trained model on validation and test seasons, split by season so no game leaks. Prototype: illustrative numbers, not a real training run.",
  },
  review: {
    title: "Real output of this game",
    text: "Each player's real points, rebounds and assists per minute in this game, weighted by the priorities the plan used. Plan minutes of a player who did not play are shared among the plan's other players, as the real side is scaled to 240.",
  },
  trade: {
    title: "Plan value before and after",
    text: "The game plan solved with the roster before and after the trade, same priorities and limits. The difference is the trade value for that game.",
  },
} as const;

export type SourceKey = keyof typeof SOURCES;
