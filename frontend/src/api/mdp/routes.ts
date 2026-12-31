// MDP routes: the substitution order and the plan of the next games.
import { getKept, postKept } from "../client";
import type { PlanRequest } from "../genetic-algorithm/types";
import type { ClosingPlan, HorizonPlan, HorizonRequest, RestPlan, RestRequest, Risk, SubstitutionsResult } from "./types";

// MDP: the lineup of each 4-minute block, from the GA minutes. Page: Plan (Substitutions).
// POST /season/{team_id}/games/{game_id}/substitutions
export const postSubstitutions = (teamId: string, gameId: string, req: PlanRequest) =>
  postKept<SubstitutionsResult>(`/season/${teamId}/games/${gameId}/substitutions`, req);

// MDP: the effort of each of the next games. Page: Plan (Next games).
// POST /season/{team_id}/games/{game_id}/horizon
export const postHorizon = (teamId: string, gameId: string, req: HorizonRequest) =>
  postKept<HorizonPlan>(`/season/${teamId}/games/${gameId}/horizon`, req);

// MDP: when the starters can rest in the last quarter. Page: Plan (Last quarter).
// GET /season/{team_id}/games/{game_id}/closing
export const getClosing = (teamId: string, gameId: string, risk: Risk) => getKept<ClosingPlan>(`/season/${teamId}/games/${gameId}/closing?risk=${risk}`);

// Rest nights: the cost of each night and the best nights together. Page: Plan (Next games, Rest nights).
// POST /season/{team_id}/games/{game_id}/rest
export const postRest = (teamId: string, gameId: string, req: RestRequest) => postKept<RestPlan>(`/season/${teamId}/games/${gameId}/rest`, req);
