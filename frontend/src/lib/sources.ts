// Where every number on the screen comes from, in plain words. A value that a model produced carries one of these
// as a tooltip. The methods behind them are on the Models page and in docs/MODELS.md.
export const SOURCES = {
  win: {
    title: "Win chance before your plan",
    text: "Learned from real games since 2019-20. It reads the players who can play, the results of both teams this season, home court and who played yesterday. It assumes your usual rotation.",
  },
  winPlan: {
    title: "Win chance with your plan",
    text: "The win chance of the game, moved by your plan: how much the players on your plan usually give in their minutes, against your usual rotation, and what you lose with each player who is out.",
  },
  winHorizon: {
    title: "Win chance of a later game",
    text: "Planned with the players you have today and the rest days of the schedule. Nothing that happened later is used.",
  },
  availability: {
    title: "Who can play",
    text: "A player listed Out on the injury report does not play. For every other player the app gives a chance to play, and the plan counts on him from 60%. With fewer than 8 players left, it also counts on the next most likely ones. Your own choice always wins.",
  },
  minutes: {
    title: "Expected minutes",
    text: "What this player usually plays, from his earlier games.",
  },
  stats: {
    title: "Expected stats",
    text: "Learned from the earlier games of each player. With fewer than 5 games this season, it is the average of his last 10 games.",
  },
  range: {
    title: "Likely range",
    text: "8 times out of 10, the real number falls inside this range.",
  },
  teamLine: {
    title: "Expected team stats",
    text: "The expected stats of the players who can play, added up for a full game. The win chance also reads team strength, rest and home court, so it can favour the team with the smaller numbers.",
  },
  faceoff: {
    title: "What each player adds",
    text: "The points that a player adds to the predicted margin in his usual minutes, against the weakest player of the 2 rotations. It comes from his box scores, his plus-minus and his minutes. It does not say who guards whom.",
  },
  needs: {
    title: "What this game asks for",
    text: "The app compares the expected stats of both teams, the players missing on each side and the win chance.",
  },
  ahp: {
    title: "How much each stat counts",
    text: "It comes from comparing 2 things at a time: which one matters more, and by how much.",
  },
  vpm: {
    title: "Value per minute",
    text: "The points, rebounds and assists a player usually gives in 1 minute, with what you said matters most.",
  },
  plan: {
    title: "The plan",
    text: "The app tries thousands of line-ups and keeps the one that gives the most, without moving players far from their usual minutes or position.",
  },
  planMinutes: {
    title: "Planned minutes",
    text: "240 minutes in total. A player gets 8 to 36, at most 32 when he played the day before, and a starter gets 20 or more.",
  },
  mdp: {
    title: "Substitution order",
    text: "The app picks the 5 on court every 4 minutes, with the minutes of your plan. It follows the usual order of real coaches, gives players a rest and avoids needless changes.",
  },
  goals: {
    title: "The plan for your goals",
    text: "The app scores up to 8 different plans on winning, resting key players and playing the young ones. What you said matters most decides the order.",
  },
  closing: {
    title: "When to rest the starters",
    text: "Learned from 4,117 real last quarters. For each score and time left, it compares playing the starters with resting them for the next 2 minutes.",
  },
  closingCoach: {
    title: "What real coaches do",
    text: "The average number of starters on court in real games with nearly the same score and time left.",
  },
  closingProof: {
    title: "Checked on real games",
    text: "We read every game of 2025-26, which the app had not learned from, found the first moment when it says rest, and looked at the final result.",
  },
  horizon: {
    title: "Plan of the next games",
    text: "The app shares the effort over the games to give the best chance of your goal, with a limit on the minutes of each player.",
  },
  rest: {
    title: "Cost of a night off",
    text: "The app plans the game with him and without him. The cost is the difference between the 2 win chances. Real teams lost more than the app counts when their best player was out, so the real cost can be higher.",
  },
  restBest: {
    title: "The best nights",
    text: "The app compares every way to give each player 1 night off, with at most 2 players off on the same night.",
  },
  goal: {
    title: "Chance of your goal",
    text: "The chance to win at least this many of the games.",
  },
  sim: {
    title: "The rest of the season",
    text: "The app plays the games left 10,000 times and counts the wins each time.",
  },
  errors: {
    title: "Right or wrong so far",
    text: "Every prediction was made before the game, then compared with what happened.",
  },
  metrics: {
    title: "Test on real games",
    text: "Measured on seasons that the app had not seen when it learned.",
  },
  evaluation: {
    title: "Test of the plans",
    text: "The app planned real games with only what was known the day before. Then we counted what the players really gave per minute in those games.",
  },
  trade: {
    title: "Value of a trade",
    text: "The app plans the minutes of both teams with and without the trade, and turns the difference into wins over the games left. Doing nothing counts as 0.",
  },
} as const;

export type SourceKey = keyof typeof SOURCES;
