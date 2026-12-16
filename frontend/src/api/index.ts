// The only data access of the app: one function per route, grouped by the algorithm that makes the data
// (see docs/FRONTEND_DATA_MAP.md). Each function answers from the mock layer (./mock) when VITE_USE_MOCK is on
// (the default) and calls the backend route named in its comment when it is off. See src/config.ts.
import { BOS, DEMO_GAME_ID, SEASON_START } from "./mock/facts";

export { BOS as MY_TEAM_ID, DEMO_GAME_ID, SEASON_START as SEASON };

export { RequestError, previewState } from "./client";
export type { PreviewState } from "./client";

export * from "./common";
export * from "./combined";
export * from "./data/types";
export * from "./data/routes";
export * from "./linear-regression/types";
export * from "./linear-regression/routes";
export * from "./ridge/types";
export * from "./genetic-algorithm/types";
export * from "./genetic-algorithm/routes";
export * from "./mdp/types";
export * from "./mdp/routes";
export * from "./ahp/types";
export * from "./ahp/routes";
export * from "./undecided/types";
export * from "./undecided/routes";
