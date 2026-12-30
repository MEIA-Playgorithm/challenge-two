// Genetic algorithm routes: the game plan.
import { postJson } from "../client";
import type { AbsencePlans, PlanChecks, PlanRequest, TradeRequest, TradeResult, TradeSearch, TradeSearchRequest } from "./types";

// GA: 10 runs. Page: Plan (Why this plan, Seeds).
// POST /season/{team_id}/games/{game_id}/plan/checks
export const postPlanChecks = (teamId: string, gameId: string, req: PlanRequest) =>
  postJson<PlanChecks>(`/season/${teamId}/games/${gameId}/plan/checks`, req);

// GA + linear regression: a trade with any team, judged for both. Page: Trades.
// POST /season/{team_id}/games/{game_id}/trade
export const postTrade = (teamId: string, gameId: string, req: TradeRequest) =>
  postJson<TradeResult>(`/season/${teamId}/games/${gameId}/trade`, req);

// GA: the plan of the game without each key player. Page: Plan (Rotation, Plan B).
// POST /season/{team_id}/games/{game_id}/plan/absences
export const postAbsences = (teamId: string, gameId: string, req: PlanRequest) =>
  postJson<AbsencePlans>(`/season/${teamId}/games/${gameId}/plan/absences`, req);

// Quick sum + GA: the trades that both teams can accept. Page: Trades.
// POST /season/{team_id}/games/{game_id}/trade/search
export const postTradeSearch = (teamId: string, gameId: string, req: TradeSearchRequest) =>
  postJson<TradeSearch>(`/season/${teamId}/games/${gameId}/trade/search`, req);
