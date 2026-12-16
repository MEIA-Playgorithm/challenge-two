// MDP: the substitution order. Input: the GA minutes. Output: the 5 players on court in each 4-minute block.
import type { Locks, Profile } from "../common";

// MDP. Page: Plan (Substitutions).
export type SubstitutionsRequest = {
  locks: Locks;
  profile: Profile;
  rho: number;
  availability_threshold: number;
  max_rotation?: number;
  caps?: Record<string, number>;
};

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
  max_states: number;
  fallback: string | null; // set when the MDP passed max_states and the grid shows the timeline rule
};
