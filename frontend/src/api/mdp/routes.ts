// MDP routes: the substitution order and the plan of the next games.
import { horizon } from "../mock/horizon";
import { substitutionOrder } from "../mock/mdp";
import { solve } from "../mock/plan";
import { USE_MOCK } from "../../config";
import { checkTeam, postJson, respond } from "../client";
import { planInput } from "../genetic-algorithm/routes";
import type { PlanRequest } from "../genetic-algorithm/types";
import type { HorizonPlan, HorizonRequest, SubstitutionsResult } from "./types";

// MDP: the lineup of each 4-minute block, from the GA minutes. Page: Plan (Substitutions).
// POST /season/{team_id}/games/{game_id}/substitutions
export const postSubstitutions = (teamId: string, gameId: string, req: PlanRequest) =>
  USE_MOCK
    ? respond<SubstitutionsResult>(() => {
        checkTeam(teamId);
        const input = planInput(gameId, req);
        const plan = solve(input);
        return substitutionOrder(input.pool, plan.plan, req.profile, plan.lock_error);
      }, { delay: 500 })
    : postJson<SubstitutionsResult>(`/season/${teamId}/games/${gameId}/substitutions`, req);

// MDP: the effort of each of the next games. Page: Plan (Next games).
// POST /season/{team_id}/games/{game_id}/horizon
export const postHorizon = (teamId: string, gameId: string, req: HorizonRequest) =>
  USE_MOCK
    ? respond<HorizonPlan>(() => {
        checkTeam(teamId);
        return horizon(gameId, req);
      }, { delay: 600 })
    : postJson<HorizonPlan>(`/season/${teamId}/games/${gameId}/horizon`, req);
