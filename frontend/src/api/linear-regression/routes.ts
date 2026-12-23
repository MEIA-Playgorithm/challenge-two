// Linear regression routes: game outcome.
import { getJson, postJson, query } from "../client";
import type { PlanRequest } from "../genetic-algorithm/types";
import type { ExpectedWins, PlanScore, WinChance } from "./types";

// Linear regression. Pages: Predict, Plan (Matchup).
// GET /season/{team_id}/win-chance/{game_id}
export const getWinChance = (teamId: string, gameId: string) => getJson<WinChance>(`/season/${teamId}/win-chance/${gameId}`);

// Linear regression: the win chance of the coach's plan. Page: Plan (header, plan list).
// POST /season/{team_id}/games/{game_id}/plan/win-chance
export const postPlanWinChance = (teamId: string, gameId: string, req: PlanRequest) =>
  postJson<PlanScore>(`/season/${teamId}/games/${gameId}/plan/win-chance`, req);

// Linear regression and a season simulation. Page: Season (Expected wins).
// GET /season/{team_id}/games/{game_id}/expected-wins?target=
export const getExpectedWins = (teamId: string, gameId: string, target: number | null) =>
  getJson<ExpectedWins>(`/season/${teamId}/games/${gameId}/expected-wins${query({ target })}`);
