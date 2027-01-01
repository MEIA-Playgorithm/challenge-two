import { getJson, getKept, postJson, thenForget } from "../client";
import type { LineupRanking, ReportFamily, ReportModel } from "./types";

// Ridge/forest report family. Page: Models.
export const getReportModel = (name: ReportFamily) => getJson<ReportModel>(`/training/models/${name}`);
// Ridge/forest validation comparison and refit. Page: Models.
export const trainReportModel = (name: ReportFamily) => postJson<ReportModel>(`/training/models/${name}`, {});
// Activate a stored report family version. Page: Models.
export const activateReportModel = (name: ReportFamily, version: number) => thenForget(postJson<ReportModel>(`/training/models/${name}/versions/${version}/activate`, {}));
// The players with the highest and the lowest starting-five coefficients. Page: Models, Starting fives.
export const getLineupRanking = () => getKept<LineupRanking>("/lineup-coefficients");
