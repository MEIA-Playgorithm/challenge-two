// Ridge routes: the player roles, learned from real games or a fixed rule on the ridge predictions.
import { getJson } from "../client";
import type { PlayerRoles } from "./types";

// The roles of the players of a game. Page: Models (Player roles).
// GET /season/{team_id}/games/{game_id}/roles
export const getPlayerRoles = (teamId: string, gameId: string) => getJson<PlayerRoles>(`/season/${teamId}/games/${gameId}/roles`);
