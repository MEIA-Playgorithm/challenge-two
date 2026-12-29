import { getJson, postJson } from "../client";
import type { ReportFamily, ReportModel } from "./types";

// Ridge/forest report family. Page: Models.
export const getReportModel = (name: ReportFamily) => getJson<ReportModel>(`/training/models/${name}`);
// Ridge/forest validation comparison and refit. Page: Models.
export const trainReportModel = (name: ReportFamily) => postJson<ReportModel>(`/training/models/${name}`, {});
// Activate a stored report family version. Page: Models.
export const activateReportModel = (name: ReportFamily, version: number) => postJson<ReportModel>(`/training/models/${name}/versions/${version}/activate`, {});
