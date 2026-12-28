import { getJson } from "../client";
import type { Evaluation } from "./types";

// Genetic algorithm, MDPs, ridge ranges and season simulation, scored on real games. Page: Models (Decisions).
// GET /evaluation
export const getEvaluation = () => getJson<Evaluation>("/evaluation");
