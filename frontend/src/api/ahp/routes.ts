// AHP routes: static priorities.
import { getJson, postJson } from "../client";
import type { AhpRequest, Priorities } from "./types";

// AHP: the fixed profiles. Page: Plan (Strategy).
// GET /priorities/profiles
export const getProfiles = () => getJson<Priorities[]>("/priorities/profiles");

// AHP: custom weights from pair comparisons. Page: Plan (Strategy).
// POST /priorities/ahp
export const postAhp = (req: AhpRequest) => postJson<Priorities>("/priorities/ahp", req);
