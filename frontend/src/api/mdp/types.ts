// MDP: the substitution order. Input: the GA minutes. Output: the 5 players on court in each 4-minute block.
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
