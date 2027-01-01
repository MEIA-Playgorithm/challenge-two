// The only data access of the app: one function for each backend route, grouped by the algorithm that makes
// the data (see docs/FRONTEND_DATA_MAP.md).
export { RequestError, readyValue } from "./client";

export * from "./common";
export * from "./combined";
export * from "./data/types";
export * from "./data/routes";
export * from "./linear-regression/types";
export * from "./linear-regression/routes";
export * from "./ridge/types";
export * from "./ridge/routes";
export * from "./genetic-algorithm/types";
export * from "./genetic-algorithm/routes";
export * from "./mdp/types";
export * from "./mdp/routes";
export * from "./ahp/types";
export * from "./ahp/routes";
export * from "./evaluation/types";
export * from "./evaluation/routes";
export * from "./report-models/types";
export * from "./report-models/routes";
export * from "./win/types";
export * from "./win/routes";
export * from "./availability/routes";
