// AHP routes: the priorities of the stats and the goals of the coach.
import { getKept, postKept } from "../client";
import type { AhpRequest, GoalsRequest, GoalsResult, Priorities } from "./types";

// AHP: the fixed profiles. Page: Plan (Strategy).
// GET /priorities/profiles
export const getProfiles = () => getKept<Priorities[]>("/priorities/profiles");

// AHP: custom weights from pair comparisons. Page: Plan (Strategy).
// POST /priorities/ahp
export const postAhp = (req: AhpRequest) => postKept<Priorities>("/priorities/ahp", req);

// AHP: the plans of a game in the order that the goals of the coach give. Page: Plan (Strategy).
// POST /season/{team_id}/games/{game_id}/goals
export const postGoals = (teamId: string, gameId: string, req: GoalsRequest) => postKept<GoalsResult>(`/season/${teamId}/games/${gameId}/goals`, req);
