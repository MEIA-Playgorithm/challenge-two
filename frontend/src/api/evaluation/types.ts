// The evaluation of the decisions on real games. backend/src/evaluate.py makes it and the backend serves the saved
// results. It scores the genetic algorithm, the 2 MDPs, the ridge ranges and the season simulation.

// A mean with its 95% interval, from a bootstrap of the game days.
export type Difference = { mean: number; low: number; high: number };

// The plan minus the real minutes of the coach (same players), in groups of games by their final margin. Page: Models (Decisions).
export type CloseGames = {
  season: number;
  groups: { name: string; games: number; gain: Difference; gain_no_forecast: Difference; ahead: number; stars_plan: number; stars_coach: number }[];
};

// Page: Models (Decisions).
export type Evaluation = {
  created: string;
  season: number;
  model_versions: Record<string, number>;
  // Genetic algorithm: the plan against other ways to share the minutes, valued with the real production.
  plans: {
    same_players: boolean; // true: the plan and the coach choose from the players who played. false: the plan knows only the injury report
    games: number;
    value: number;
    comparisons: {
      name: string; // a rule plan, or real_minutes for the minutes the coach gave
      difference: Difference;
      ahead: number;
    }[];
    minutes_mae: number;
    planned_players: number;
    real_players: number;
    absent_share: number;
  }[];
  // The plan minus the real minutes with another weight of the predicted rate (same players).
  prior_checks: { prior_minutes: number; difference: Difference }[];
  // Genetic algorithm: the distance to the exact best plan, in % of its score.
  search: { plans: number; mean_gap: number; worst_gap: number; exact_share: number; mean_seconds: number };
  // Substitution MDP: the gain in expected value over 2 simple orders, in %.
  orders: { games: number; fixed_gain: Difference; greedy_gain: Difference; choice_share: number };
  // What changes when 1 setting that people chose by hand goes from used to value.
  sensitivity: {
    games: number;
    // minutes_moved: of the 240. difference: the real value of the new plan minus the one of the plan of the app.
    plans: { setting: string; used: number; value: number; minutes_moved: number; starters_changed: number; difference: Difference }[];
    // The gain of the substitution MDP over the 2 simple orders, in %.
    orders: { setting: string; used: number; value: number; fixed_gain: number; greedy_gain: number }[];
  };
  // Ridge: the share of the real results inside the 80% range.
  ranges: { season: number; target: string; rows: number; coverage: number }[];
  // Season simulation: the 90% interval of the final wins, with and without the strength shift.
  spreads: { season: number; share: number; strength_shift: number; teams: number; coverage: number; width: number; mae: number; crps: number }[];
  // The mean CRPS of each strength shift on the season that chose it. Lower is better.
  shift_scores: { strength_shift: number; crps: number }[];
  // Next games MDP: the mean chance of the goal, computed by the model.
  goals: { plans: number; games: number; target: number; mdp: number; closest_game: number; game_by_game: number };
  // Substitution MDP: 4 policies on the same states. The gaps are the distance to the exact MDP, in %.
  policies: {
    games: number;
    paths: number; // simulated paths of game contexts
    genetic_runs: number;
    mean_run_gap: number; // of 1 run of the genetic algorithm, not the best one
    mean_states: number;
    mean_choice_states: number; // the states with 2 or more lineups
    policies: {
      name: string; // mdp, genetic, fixed or greedy
      expected: number;
      simulated: number;
      mean_gap: number;
      worst_gap: number;
      exact_share: number;
      simulated_loss: number; // the MDP minus the policy on the same paths, with its 95% interval
      simulated_loss_low: number;
      simulated_loss_high: number;
    }[];
    grid: { persistence: number; fatigue: number; genetic_gap: number; fixed_gap: number; greedy_gap: number }[];
  };
};
