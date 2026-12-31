import type { Goal, GoalsRequest, HorizonRequest, PlanRequest, RestRequest } from "../api";

// The requests of the plan pages. The pages and the background loading build them here, so they ask the same question
// and share 1 answer.

export const GOAL_PAIRS: [Goal, Goal][] = [
  ["win", "rest"],
  ["win", "young"],
  ["rest", "young"],
];
// The 3 buttons of the Strategy tab, as positions of the sliders. The answers of each one agree with each other.
export const GOAL_CHOICES: Record<Goal, number[]> = { win: [4, 4, 0], rest: [-4, 0, 4], young: [0, -4, -4] };
export const FIRST_PAIRS = GOAL_CHOICES.win; // before the coach chooses
export const REST_GAMES = 5;
export const REST_GOAL = 3;
export const EFFORT_GAMES = 3;
export const EFFORT_GOAL = 2;

export const inWindow = (goal: number, games: number, left: number) => Math.max(1, Math.min(goal, games, left));

const toValue = (v: number) => (v >= 0 ? v + 1 : 1 / (1 - v)); // slider (-8 to 8) to the answer of a pair (1/9 to 9)

export const goalsRequest = (request: PlanRequest, pairs: number[]): GoalsRequest => ({
  pairs: GOAL_PAIRS.map(([a, b], i) => ({ a, b, value: toValue(pairs[i]!) })),
  locks: request.locks,
  profile: request.profile,
});

export const restRequest = (request: PlanRequest, target: number, resting: string[]): RestRequest => ({
  games: REST_GAMES,
  target,
  resting,
  locks: request.locks,
  profile: request.profile,
  max_rotation: request.max_rotation,
});

export const horizonRequest = (request: PlanRequest, target: number): HorizonRequest => ({
  games: EFFORT_GAMES,
  target,
  locks: request.locks,
  profile: request.profile,
  max_rotation: request.max_rotation,
});

// What each page asks when the coach opens it for the first time. left is the number of games left in the season.
export const firstGoals = (request: PlanRequest) => goalsRequest(request, FIRST_PAIRS);
export const firstRest = (request: PlanRequest, left: number) => restRequest(request, inWindow(REST_GOAL, REST_GAMES, left), []);
export const firstHorizon = (request: PlanRequest, left: number) => horizonRequest(request, inWindow(EFFORT_GOAL, EFFORT_GAMES, left));
