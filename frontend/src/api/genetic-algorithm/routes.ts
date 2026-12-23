// Genetic algorithm routes: the game plan.
import { postJson } from "../client";
import type { PlanChecks, PlanRequest, TradeRequest, TradeResult } from "./types";

// GA: 10 runs and the contingencies. Page: Plan (Why this plan, Seeds and If out).
// POST /season/{team_id}/games/{game_id}/plan/checks
export const postPlanChecks = (teamId: string, gameId: string, req: PlanRequest) =>
  postJson<PlanChecks>(`/season/${teamId}/games/${gameId}/plan/checks`, req);

// GA: the plan before and after a trade with the opponent of the game. Page: Trades.
// POST /season/{team_id}/games/{game_id}/trade
export const postTrade = (teamId: string, gameId: string, req: TradeRequest) =>
  postJson<TradeResult>(`/season/${teamId}/games/${gameId}/trade`, req);
