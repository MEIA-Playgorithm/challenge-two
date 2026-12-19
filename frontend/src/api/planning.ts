import { request } from "./request";
import { routes } from "./routes";

// A lock on one player. "out" cannot play. "starter" must start.
export type Lock = "out" | "starter";

export type Criterion = { key: string; label: string; hint: string; benefit: boolean };
// A profile of the coach: an AHP pair matrix over the criteria, with its weights and its consistency ratio.
export type Preset = { name: string; comparisons: number[][]; weights: number[]; consistency_ratio: number };
export type PlanningCriteria = { criteria: Criterion[]; presets: Preset[] };

// The criteria of the ranking and the profiles of the coach.
export async function getPlanningCriteria(signal?: AbortSignal): Promise<PlanningCriteria> {
    const response = await request(routes.planningCriteria, { signal });
    return response.json();
}

export type MinutesLimits = {
    total: number;
    min_player: number;
    max_player: number;
    min_rotation: number;
    max_rotation: number;
    max_tired: number;
    min_starter: number;
    step: number;
};

type PlanPlayer = {
    player_id: string;
    name: string;
    position: string;
    production: number;
    availability: number;
    // The TOPSIS closeness of the player for the profile of the coach: 1 is the ideal player.
    closeness: number;
    predicted_minutes: number;
    value_per_minute: number;
    tired: boolean;
    can_start: boolean;
};

export type GamePlan = {
    method: "linear_program" | "genetic_algorithm";
    starters: { player_id: string; slot: "G" | "F" | "C" }[];
    minutes: { player_id: string; minutes: number }[];
    objective: number;
    feasible: boolean;
    seconds: number;
    // The best value of each generation of the genetic algorithm. Empty for the linear program.
    history: number[];
};

export type PlanResult = {
    lock_error: string | null;
    // A problem that is not a lock, for example no plan meets the limits.
    error: string | null;
    players: PlanPlayer[];
    // The plan in use: the exact plan of the 0/1 linear program. null when there is a lock error or an error.
    plan: GamePlan | null;
    // The plan of the genetic algorithm for the same problem.
    genetic_algorithm: GamePlan | null;
    // (exact value - genetic value) / exact value. null when a plan breaks a limit.
    gap: number | null;
    weights: { weights: number[]; consistency_ratio: number; consistent: boolean };
    limits: MinutesLimits;
};

// Plans the starting five and the minutes of one team for one game, exactly and with a genetic algorithm.
export async function getPlan(
    teamId: string,
    gameId: string,
    comparisons: number[][],
    locks: Record<string, Lock>,
    signal?: AbortSignal,
): Promise<PlanResult> {
    const response = await request(routes.gamePlan(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comparisons, locks }),
        signal,
    });
    return response.json();
}

export type SubstitutionsResponse = {
    lock_error: string | null;
    // A problem that is not a lock, for example the state cap. The rest is empty.
    error: string | null;
    block_minutes: number;
    blocks: number;
    contexts: string[];
    // One path per context. Each lineup has 5 player ids, one per block.
    paths: { context: string; lineups: string[][] }[];
    expected_value: number;
    states: number;
    seconds: number;
};

// Chooses the 5 players of each block with a Markov decision process.
export async function getSubstitutions(
    teamId: string,
    gameId: string,
    comparisons: number[][],
    locks: Record<string, Lock>,
    signal?: AbortSignal,
): Promise<SubstitutionsResponse> {
    const response = await request(routes.gameSubstitutions(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comparisons, locks }),
        signal,
    });
    return response.json();
}

export type RestGame = {
    game_id: string;
    date: string;
    opponent_id: string;
    home: boolean;
    back_to_back: boolean;
    win_chance: number;
    weight: number;
};

export type RestPlayer = {
    player_id: string;
    name: string;
    position: string;
    value: number;
    load_managed: boolean;
    reason: "tired" | "age" | "tired and age" | null;
    // One value for each game: true when the player plays.
    plays: boolean[];
};

export type RestResponse = {
    lock_error: string | null;
    error: string | null;
    games: RestGame[];
    players: RestPlayer[];
    objective: number;
    // null when the baseline breaks a rule.
    baseline_objective: number | null;
    back_to_back_rests: number;
    seconds: number;
    settings: { games: number; load_age: number; base_weight: number; min_rotation: number; max_rotation: number };
};

// Plans who plays and who rests over the next games (0/1 linear programming). It sends the comparisons and the locks.
export async function getRest(
    teamId: string,
    gameId: string,
    comparisons: number[][],
    locks: Record<string, Lock>,
    signal?: AbortSignal,
): Promise<RestResponse> {
    const response = await request(routes.gameRest(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comparisons, locks }),
        signal,
    });
    return response.json();
}
