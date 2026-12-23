// MDP routes: the substitution order.
import { substitutionOrder } from "../mock/mdp";
import { solve } from "../mock/plan";
import { USE_MOCK } from "../../config";
import { checkTeam, postJson, respond } from "../client";
import { planInput } from "../genetic-algorithm/routes";
import type { PlanRequest } from "../genetic-algorithm/types";
import type { SubstitutionsResult } from "./types";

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
