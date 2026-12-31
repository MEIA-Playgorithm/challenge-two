import { getJson, postJson, thenForget } from "../client";
import type { WinModelVersion } from "./types";
// Binary classifier evidence. Page: Models, Who wins.
export const getWinModel = () => getJson<WinModelVersion>("/training/models/game_win");
// Compare the fixed grid, select on validation and refit. Page: Models, Who wins.
export const trainWinModel = () => postJson<WinModelVersion>("/training/models/game_win", {});
// Activate a stored classifier version. Page: Models, Who wins.
export const activateWinModel = (version: number) => thenForget(postJson<WinModelVersion>(`/training/models/game_win/versions/${version}/activate`, {}));
