// AHP routes: static priorities.
import { ahp, profilesList } from "../mock/plan";
import { USE_MOCK } from "../../config";
import { getJson, postJson, respond } from "../client";
import type { AhpRequest, Priorities } from "./types";

// AHP: the fixed profiles. Page: Plan (Strategy).
// GET /priorities/profiles
export const getProfiles = () =>
  USE_MOCK ? respond<Priorities[]>(profilesList, { delay: 80 }) : getJson<Priorities[]>("/priorities/profiles");

// AHP: custom weights from pair comparisons. Page: Plan (Strategy).
// POST /priorities/ahp
export const postAhp = (req: AhpRequest) =>
  USE_MOCK ? respond<Priorities>(() => ahp(req), { delay: 80 }) : postJson<Priorities>("/priorities/ahp", req);
