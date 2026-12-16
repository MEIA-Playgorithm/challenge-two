// Linear regression routes: game outcome.
import { EVIDENCE } from "../mock/evidence";
import { GAMES } from "../mock/facts";
import { scorePlan } from "../mock/gameplan";
import { expectedWins, gameOrThrow, winChance } from "../mock/predict";
import { USE_MOCK } from "../../config";
import { checkTeam, getJson, postJson, query, respond } from "../client";
import type { Evidence } from "../common";
import type { ExpectedWins, PlanScore, PlanScoreRequest, WinChance } from "./types";

// Linear regression. Pages: Predict, Plan (Matchup).
// GET /season/{team_id}/win-chance/{game_id}
export const getWinChance = (teamId: string, gameId: string) =>
  USE_MOCK
    ? respond(() => {
        checkTeam(teamId);
        return winChance(gameOrThrow(gameId));
      })
    : getJson<WinChance>(`/season/${teamId}/win-chance/${gameId}`);

// Linear regression: the win chance of the coach's plan. Page: Plan (header, plan list).
// Proposed: POST /season/{team_id}/games/{game_id}/plan/win-chance. Plans with the coach's choices
// and scores the plan with the win model and the matchup needs.
export const postPlanWinChance = (teamId: string, gameId: string, req: PlanScoreRequest) =>
  USE_MOCK
    ? respond<PlanScore>(() => {
        checkTeam(teamId);
        return scorePlan(gameOrThrow(gameId), req);
      }, { delay: 450 })
    : postJson<PlanScore>(`/season/${teamId}/games/${gameId}/plan/win-chance`, req);

// Linear regression and a season simulation. Page: Season (Expected wins).
// GET /season/{team_id}/games/{game_id}/expected-wins?target=
export const getExpectedWins = (teamId: string, gameId: string, target: number | null) =>
  USE_MOCK
    ? respond<ExpectedWins>(
        () => {
          checkTeam(teamId);
          const idx = GAMES.findIndex((g) => g.game_id === gameId);
          if (idx < 0) throw { status: 404, detail: `Unknown game ${gameId}` };
          return expectedWins(idx, target);
        },
        { delay: 900 },
      )
    : getJson<ExpectedWins>(`/season/${teamId}/games/${gameId}/expected-wins${query({ target })}`);

// Linear regression (Models, Game result). Ridge models use it too (Models, Minutes and Player stats).
// GET /training/models/{name}/evidence
export const getEvidence = (name: string) =>
  USE_MOCK
    ? respond<Evidence>(() => {
        const e = EVIDENCE[name];
        if (!e) throw { status: 404, detail: `No evidence file for ${name}.` };
        return e;
      })
    : getJson<Evidence>(`/training/models/${name}/evidence`);
