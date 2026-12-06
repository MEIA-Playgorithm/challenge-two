import { request } from "./request";
import { routes } from "./routes";

export type Criterion = { key: string; label: string; hint: string; benefit: boolean };
export type Preset = { name: string; comparisons: number[][]; weights: number[]; consistency_ratio: number };
export type Correlation = { a: string; b: string; r: number };
export type PlanningCriteria = { criteria: Criterion[]; presets: Preset[] };

// The criteria of the ranking and the coach presets.
export async function getPlanningCriteria(signal?: AbortSignal): Promise<PlanningCriteria> {
    const response = await request(routes.planningCriteria, { signal });
    return response.json();
}

export type Correlations = { correlations: Correlation[]; checked: string[] };

// The correlations between the criteria. The first call can take about 2 minutes.
export async function getPlanningCorrelations(signal?: AbortSignal): Promise<Correlations> {
    const response = await request(routes.planningCorrelations, { signal });
    return response.json();
}

// A lock on one player. "out" cannot play. "starter" must start.
export type Lock = "out" | "starter";

export type RankedPlayer = {
    player_id: string;
    name: string;
    position: string;
    closeness: number;
    rank: number;
    starter: boolean;
    // The assigned starting slot. null when the player does not start.
    slot: "G" | "F" | "C" | null;
    off_position: boolean;
    availability: number;
    can_start: boolean;
    // One value for each criterion, in the order of the criteria.
    values: number[];
};

export type Starting = { objective: number; greedy_objective: number; off_position_fit: number; availability_threshold: number };

export type Ranking = {
    starting: Starting | null;
    weights: number[];
    consistency_ratio: number;
    consistent: boolean;
    lock_error: string | null;
    players: RankedPlayer[];
};

// Ranks the players of one team for one game (AHP weights and TOPSIS). The comparisons follow the order of the criteria.
export async function getRanking(
    teamId: string,
    gameId: string,
    comparisons: number[][],
    locks: Record<string, Lock>,
    signal?: AbortSignal,
): Promise<Ranking> {
    const response = await request(routes.gameRanking(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comparisons, locks }),
        signal,
    });
    return response.json();
}

export type MinutesPlan = {
    objective: number;
    seconds: number;
    limits_met: boolean;
    minutes: { player_id: string; minutes: number }[];
};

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

export type MinutesResponse = {
    lock_error: string | null;
    // null when there is a lock error or no plan meets the limits.
    plan: MinutesPlan | null;
    limits: MinutesLimits;
};

// Plans the minutes of one team for one game with 0/1 linear programming.
export async function getMinutes(
    teamId: string,
    gameId: string,
    comparisons: number[][],
    locks: Record<string, Lock>,
    signal?: AbortSignal,
): Promise<MinutesResponse> {
    const response = await request(routes.gameMinutes(teamId, gameId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comparisons, locks }),
        signal,
    });
    return response.json();
}

export type SubstitutionPolicy = { policy: "mdp" | "fixed" | "greedy"; label: string; expected_value: number };

export type SubstitutionsResponse = {
    lock_error: string | null;
    // A problem that is not a lock, for example the state cap. The rest is empty.
    error: string | null;
    block_minutes: number;
    blocks: number;
    // The game contexts, for example balanced, playmaking and rebounding.
    contexts: string[];
    policies: SubstitutionPolicy[];
    // The gain of the MDP over the fixed timeline, with a 95% interval.
    simulated_gain: { mean: number; low: number; high: number; paths: number };
    // The MDP lineups of each block if the context held the whole game. Each lineup has 5 player ids.
    paths: { context: string; lineups: string[][] }[];
    fixed: string[][];
    states: number;
    seconds: number;
};

// Chooses the 5 players of each block with a Markov decision process. It sends the comparisons and the locks.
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

export type EvaluationPlan = {
    plan: "chosen" | "default" | "equal";
    label: string;
    starters: string[];
    minutes: { player_id: string; minutes: number }[];
    // The goal of the minutes plan: production x closeness x availability x minutes.
    objective: number;
    // The predicted margin of the plus-minus lineup model.
    margin: number;
    limits_met: boolean;
};

export type EvaluationPlayer = { player_id: string; name: string; position: string; points: number; production: number; plus_minus_per_48: number | null };

export type EvaluationResponse = {
    lock_error: string | null;
    error: string | null;
    // null when there are no plans.
    win_chance: number | null;
    plans: EvaluationPlan[];
    players: EvaluationPlayer[];
    best_objective: EvaluationPlan["plan"] | null;
    best_margin: EvaluationPlan["plan"] | null;
};

// Scores 3 plans (chosen, default and equal minutes) on the plan value and on the predicted margin. It sends the comparisons and the locks.
export async function getEvaluation(
    teamId: string,
    gameId: string,
    comparisons: number[][],
    locks: Record<string, Lock>,
    signal?: AbortSignal,
): Promise<EvaluationResponse> {
    const response = await request(routes.gameEvaluation(teamId, gameId), {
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
