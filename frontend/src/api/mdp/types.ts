// Markov decision process (MDP): the substitution order and the plan of the next games.
// The rest nights use no MDP: the app compares every allowed choice of nights.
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

// MDP: how much win chance the coach gives up for the rest of his starters. Page: Plan (Last quarter).
export type Risk = "careful" | "normal" | "bold";

// MDP: the advice with some minutes left. Each list has 1 value for each lead of ClosingPlan. Page: Plan (Last quarter).
export type ClosingMoment = {
  minutes_left: number;
  usual_starters: number; // starters on court in close games
  limits: { ahead: number | null; behind: number | null }; // the starters rest from this lead or deficit on; null: never
  rests: boolean[];
  play: number[]; // win chance when the starters play the next 2 minutes
  rest: number[]; // win chance when they rest
  coach: number[]; // mean number of starters that real coaches had on court
};

// Real data against the rule of the MDP: the last quarter of a game already played. Page: Plan (Last quarter).
export type PastQuarter = {
  game_id: string;
  leads: number[]; // every 2 minutes, from 12 minutes left to the end
  starters: number[]; // on court in each of the 2 minutes
  won: boolean;
  rest_step: number | null; // the first moment when the rule says rest
  starter_minutes_after: number; // what the starters still played from there, added over the 5 of them
  turned: boolean; // the result changed after the rule said rest
};

// MDP: when the starters can rest in the last quarter. Page: Plan (Last quarter).
export type ClosingPlan = {
  risk: Risk;
  price: number; // win chance given up for 1 minute of rest of 1 starter
  margin: number; // the predicted margin of the game, from linear regression
  leads: number[];
  moments: ClosingMoment[]; // from 12 to 2 minutes left
  past: PastQuarter[]; // the games of the team before this one
  // The rule on the real games of the test season.
  proof: { team_games: number; turned: number; starter_minutes_after: number; starter_minutes_saved: number; win_chance_lost: number };
  season: string;
  calibration_error: number; // mean error of the win chance, from 0 to 1
  states: number; // states of the MDP
};

// Rest nights: the choices of the coach. Page: Plan (Next games, Rest nights).
export type RestRequest = HorizonRequest & { resting: string[] }; // the players who need 1 night each

// Rest nights: one way to choose the nights. Page: Plan (Next games, Rest nights).
export type RestChoice = {
  name: "nobody" | "best" | "back_to_back" | "worst";
  nights: Record<string, string>; // the game that each player misses
  win_chances: number[];
  expected_wins: number;
  target_probability: number;
};

// Rest nights: what each night costs without each key player. The minutes come from the GA and the win chances
// from linear regression. Page: Plan (Next games, Rest nights).
export type RestPlan = {
  games: { game_id: string; date: string; opponent_id: string; home: boolean; back_to_back: boolean; win_chance: number }[];
  players: { player_id: string; name: string; predicted_minutes: number; costs: (number | null)[]; cheapest: number | null }[]; // null: he cannot rest
  target: number;
  most_on_a_night: number;
  nobody: RestChoice;
  choices: RestChoice[]; // the best nights first; empty when nobody rests
  compared: number;
};
