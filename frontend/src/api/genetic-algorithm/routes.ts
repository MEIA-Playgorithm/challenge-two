// Genetic algorithm routes: the game plan.
import { DEMO_GAME_ID } from "../mock/facts";
import { horizon } from "../mock/horizon";
import { LIMITS, planChecks, poolFrom, solve } from "../mock/plan";
import { gameOrThrow, gamePlayers } from "../mock/predict";
import { USE_MOCK } from "../../config";
import { checkTeam, postJson, respond } from "../client";
import type { HorizonPlan, HorizonRequest, PlanChecks, PlanRequest, PlanResult, TradeRequest, TradeResult } from "./types";

// Input of the mock planner, shared with the MDP route (the MDP reads the GA plan).
export function planInput(gameId: string, req: PlanRequest) {
  const game = gameOrThrow(gameId);
  return { ...req, pool: poolFrom(gamePlayers(game, "us").players), rho: 0.04, threshold: 0.5 };
}

// GA: the starters and the minutes. Pages: Plan (Rotation, Why this plan), court.
// POST /season/{team_id}/games/{game_id}/plan
export const postPlan = (teamId: string, gameId: string, req: PlanRequest) =>
  USE_MOCK
    ? respond<PlanResult>(() => {
        checkTeam(teamId);
        return solve(planInput(gameId, req));
      }, { delay: 450 })
    : postJson<PlanResult>(`/season/${teamId}/games/${gameId}/plan`, req);

// GA: 10 runs and the contingencies. Page: Plan (Why this plan, Seeds and If out).
// POST /season/{team_id}/games/{game_id}/plan/checks
export const postPlanChecks = (teamId: string, gameId: string, req: PlanRequest) =>
  USE_MOCK
    ? respond<PlanChecks>(() => {
        checkTeam(teamId);
        return planChecks(planInput(gameId, req));
      }, { delay: 700 })
    : postJson<PlanChecks>(`/season/${teamId}/games/${gameId}/plan/checks`, req);

// GA: the minutes split over the next games. Page: Plan (Next games).
// Proposed: POST /season/{team_id}/games/{game_id}/horizon. The next games planned together.
export const postHorizon = (teamId: string, gameId: string, req: HorizonRequest) =>
  USE_MOCK
    ? respond<HorizonPlan>(() => {
        checkTeam(teamId);
        return horizon(gameId, req);
      }, { delay: 600 })
    : postJson<HorizonPlan>(`/season/${teamId}/games/${gameId}/horizon`, req);

// GA: the plan before and after a trade. Page: Trades.
// POST /trades/evaluate
export const postTradeEvaluate = (req: TradeRequest) =>
  USE_MOCK
    ? respond<TradeResult>(() => {
      checkTeam(req.team_id);
      const game = gameOrThrow(req.game_id);
      const ours = gamePlayers(game, "us").players;
      if (req.in.length && req.game_id !== DEMO_GAME_ID) throw { status: 422, detail: "Incoming players are in the prototype data only for the Miami game." };
      const theirs = req.in.length ? gamePlayers(game, "them").players : [];
      const pool = poolFrom(ours);
      const incoming = poolFrom(theirs.filter((p) => req.in.includes(p.player_id)));
      const after = [...pool.filter((p) => !req.out.includes(p.id)), ...incoming];
      const predicted = after.filter((p) => p.hasPrediction && p.status !== "Out").length;
      if (predicted < LIMITS.min_rotation) throw { status: 422, detail: `This trade leaves ${predicted} players with a prediction. A plan needs ${LIMITS.min_rotation}.` };
      const locksFor = (ps: typeof pool) => Object.fromEntries(ps.filter((p) => p.status === "Out").map((p) => [p.id, "out" as const]));
      const base = { profile: req.profile, rho: 0.04, threshold: 0.5 };
      const before = solve({ ...base, pool, locks: locksFor(pool) });
      const afterPlan = solve({ ...base, pool: after, locks: locksFor(after) });
      const change = (afterPlan.plan?.objective ?? 0) - (before.plan?.objective ?? 0);
      return { before, after: afterPlan, value_change: Math.round(change * 100) / 100 };
      }, { delay: 700 })
    : postJson<TradeResult>("/trades/evaluate", req);
