// Routes of the items with no algorithm chosen yet.
import { SEASON_START } from "../mock/facts";
import { playerRoles } from "../mock/evidence";
import { USE_MOCK } from "../../config";
import { getJson, query, respond } from "../client";
import type { PlayerRoles } from "./types";

// Not decided: the player roles. Page: Models (Player roles).
// GET /players/roles?season_start=
export const getPlayerRoles = (seasonStart: number) =>
  USE_MOCK
    ? respond<PlayerRoles>(() => {
        if (seasonStart !== SEASON_START) throw { status: 404, detail: `No roles for season ${seasonStart}.` };
        return playerRoles();
      }, { empty: () => ({ roles: [], players: [] }) })
    : getJson<PlayerRoles>(`/players/roles${query({ season_start: seasonStart })}`);
