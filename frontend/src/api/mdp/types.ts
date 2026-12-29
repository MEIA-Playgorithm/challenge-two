// Markov decision process (MDP): the substitution order and the plan of the next games.
import type { Locks, Profile } from "../common";

// MDP: the lineup grid of each context. Page: Plan (Substitutions).
export type SubstitutionsResult = {
  lock_error: string | null;
  error: string | null;
  block_minutes: number;
  blocks: number;
  contexts: string[];
  paths: { context: string; lineups: string[][] }[];
  expected_value: number;
  states: number;
  seconds: number;
};

// MDP: the most minutes of a player in one game. Page: Plan (Next games).
export type Effort = "light" | "normal" | "push"; // the minutes are in backend/config.yaml

// MDP: the choices of the coach for the next games. Page: Plan (Next games).
export type HorizonRequest = { games: number; target: number; locks: Locks; profile: Profile; max_rotation: number };

// MDP: one of the next games. The win chances come from linear regression. Page: Plan (Next games).
export type HorizonGame = {
  game_id: string;
  date: string;
  opponent_id: string;
  home: boolean;
  back_to_back: boolean; // played the day after the game before it
  win_chance: number; // the win model before any plan
  effort_chances: Record<Effort, number | null>; // with the GA plan of each effort; null: no possible plan
  swing: number; // P(goal | win this game) - P(goal | lose it), with the first strategy
};

// MDP: one way to choose the efforts. Page: Plan (Next games).
export type HorizonStrategy = {
  name: "mdp" | "closest_game" | "game_by_game";
  games: { game_id: string; effort: Effort; win_probability: number; minutes: { player_id: string; minutes: number }[]; resting: string[] }[];
  expected_wins: number;
  target_probability: number; // chance of at least `target` wins
  policy: { game_id: string; wins: number; effort: Effort }[]; // only the MDP has one
};

// MDP: the plan of the next games. Page: Plan (Next games).
export type HorizonPlan = {
  games: HorizonGame[];
  players: { player_id: string; name: string; load_managed: string | null }[]; // why he is load managed
  budget: number; // the most minutes of a player over the games
  back_to_back_budget: number; // the same over the 2 nights of a back-to-back
  target: number;
  strategies: HorizonStrategy[]; // the MDP first, then the 2 rules
  caps: Record<string, number>; // the most minutes of each player tonight, with the effort of the MDP; 0 for a resting player
  states: number; // states of the MDP
};
