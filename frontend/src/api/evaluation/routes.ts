import { getKept } from "../client";
import type { CloseGames, Evaluation } from "./types";

// Genetic algorithm, MDPs, ridge ranges and season simulation, scored on real games. Page: Models (Decisions).
// GET /evaluation
export const getEvaluation = () => getKept<Evaluation>("/evaluation");

// Genetic algorithm: the plan against the real coach, by how close the game was. Page: Models (Decisions).
// GET /evaluation/close-games
export const getCloseGames = () => getKept<CloseGames>("/evaluation/close-games");
