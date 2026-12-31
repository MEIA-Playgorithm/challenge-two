import { getJson } from "../client";
import type { WinModelVersion } from "../win/types";

// Gradient boosting: the chance that a player plays, with the same evidence as the classifiers of the winner.
// Page: Trust (Players). GET /training/models/player_availability
export const getPlayModel = () => getJson<WinModelVersion>("/training/models/player_availability");
