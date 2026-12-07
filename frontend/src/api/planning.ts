import { request } from "./request";
import { routes } from "./routes";

// A lock on one player. "out" cannot play. "starter" must start.
export type Lock = "out" | "starter";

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
    predicted_minutes: number;
    value_per_minute: number;
    tired: boolean;
    can_start: boolean;
};

type GamePlan = {
    starters: { player_id: string; slot: "G" | "F" | "C" }[];
    minutes: { player_id: string; minutes: number }[];
    objective: number;
    feasible: boolean;
    seconds: number;
    // The best value of each generation of the genetic algorithm.
    history: number[];
};

export type PlanResult = {
    lock_error: string | null;
    players: PlanPlayer[];
    // null when there is a lock error.
    plan: GamePlan | null;
    limits: MinutesLimits;
};

// Plans the starting five and the minutes of one team for one game with a genetic algorithm.
export async function getPlan(teamId: string, gameId: string, locks: Record<string, Lock>, signal?: AbortSignal): Promise<PlanResult> {
    const response = await request(routes.gamePlan(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ locks }),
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
export async function getSubstitutions(teamId: string, gameId: string, locks: Record<string, Lock>, signal?: AbortSignal): Promise<SubstitutionsResponse> {
    const response = await request(routes.gameSubstitutions(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ locks }),
        signal,
    });
    return response.json();
}
