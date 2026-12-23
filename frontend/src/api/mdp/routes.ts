// MDP routes: the substitution order and the plan of the next games.
import { postJson } from "../client";
import type { PlanRequest } from "../genetic-algorithm/types";
import type { HorizonPlan, HorizonRequest, SubstitutionsResult } from "./types";

// MDP: the lineup of each 4-minute block, from the GA minutes. Page: Plan (Substitutions).
// POST /season/{team_id}/games/{game_id}/substitutions
export const postSubstitutions = (teamId: string, gameId: string, req: PlanRequest) =>
  postJson<SubstitutionsResult>(`/season/${teamId}/games/${gameId}/substitutions`, req);

// MDP: the effort of each of the next games. Page: Plan (Next games).
// POST /season/{team_id}/games/{game_id}/horizon
export const postHorizon = (teamId: string, gameId: string, req: HorizonRequest) =>
  postJson<HorizonPlan>(`/season/${teamId}/games/${gameId}/horizon`, req);
