import { request } from "./request";
import { routes } from "./routes";

export type SeasonGame = {
    game_id: string;
    date: string;
    home: boolean;
    opponent_id: string;
    team_score: number;
    opponent_score: number;
};

export type SeasonGames = { season_start: number; team_id: string; games: SeasonGame[] };

// The first call can take a few seconds.
export async function getSeasonGames(teamId: string, signal?: AbortSignal): Promise<SeasonGames> {
    const response = await request(routes.seasonGames(teamId), { signal });
    return response.json();
}

export type RosterPlayer = {
    player_id: string;
    name: string;
    position: string | null;
    games: number;
    starts: number;
    minutes: number;
    points: number;
    rebounds: number;
    assists: number;
    last_game_date: string;
};

export type SeasonRoster = { season_start: number; team_id: string; before: string; players: RosterPlayer[] };

// The players who played for the team before a date. The first call can take about a minute.
export async function getSeasonRoster(teamId: string, before: string, signal?: AbortSignal): Promise<SeasonRoster> {
    const response = await request(routes.seasonRoster(teamId, before), { signal });
    return response.json();
}

export type WinChance = { game_id: string; home: boolean; win_probability: number; technique: string };

// The win chance of the team in one game. The first call can take about a minute.
export async function getWinChance(teamId: string, gameId: string, signal?: AbortSignal): Promise<WinChance> {
    const response = await request(routes.winChance(teamId, gameId), { signal });
    return response.json();
}

export type PlayerStats = { points: number; rebounds: number; assists: number };

// The prediction of one player for one game. The source is "average" when the model had no input.
export type PlayerForecast = PlayerStats & { source: "model" | "average" };

// One player of the active list of a game. The averages are the last 10 games before the date.
// Nothing here comes from the game itself.
export type GamePlayer = {
    player_id: string;
    name: string;
    position: "G" | "F" | "C";
    age: number | null;
    minutes: number | null;
    points: number | null;
    rebounds: number | null;
    assists: number | null;
    plus_minus_per_48: number | null;
    fatigue: number;
    // The chance that the player plays the game, from 0 to 1.
    availability: number;
    days_since_last_game: number | null;
    form: number;
    prediction: PlayerForecast | null;
    spread: PlayerStats | null;
};

export type GamePlayers = { game_id: string; team_id: string; date: string; technique: string; players: GamePlayer[] };

// The players of one team before one game, with their predictions. The first call can take about a minute.
export async function getGamePlayers(teamId: string, gameId: string, signal?: AbortSignal): Promise<GamePlayers> {
    const response = await request(routes.gamePlayers(teamId, gameId), { signal });
    return response.json();
}

// The errors of the predictions for one game. The stats errors are sums of absolute errors over "players" players.
export type PredictionErrorGame = {
    game_id: string;
    date: string;
    opponent_id: string;
    home: boolean;
    win_chance: number;
    won: boolean;
    correct: boolean;
    log_loss: number;
    brier: number;
    stats: { points: number; rebounds: number; assists: number; players: number };
    availability: { hits: number; total: number; played: number };
};

export type PredictionErrors = {
    team_id: string;
    game_result_technique: string;
    player_technique: string;
    games: PredictionErrorGame[];
};

// The prediction errors of every game of the season, in date order. The first call takes about 3 minutes.
export async function getPredictionErrors(teamId: string, signal?: AbortSignal): Promise<PredictionErrors> {
    const response = await request(routes.predictionErrors(teamId), { signal });
    return response.json();
}

export type ExpectedWins = {
    wins_so_far: number;
    games_played: number;
    games_left: number;
    games: { game_id: string; date: string; opponent_id: string; home: boolean; win_chance: number }[];
    mean: number;
    simulated_mean: number;
    std: number;
    interval: { low: number; high: number };
    distribution: { wins: number; exact: number; simulated: number }[];
    max_difference: number;
    simulations: number;
    seed: number;
    seconds: number;
};

// The spread of the final wins from the next game on. The route also returns the real final total
// (actual_final_wins). The type leaves it out on purpose: it is the future at the replay point.
// The first call after a backend start takes about 1.5 minutes.
export async function getExpectedWins(teamId: string, gameId: string, signal?: AbortSignal): Promise<ExpectedWins> {
    const response = await request(routes.expectedWins(teamId, gameId), { signal });
    return response.json();
}

export type BoxScorePlayer = {
    player_id: string;
    name: string;
    played: boolean;
    minutes: number | null;
    points: number | null;
    rebounds: number | null;
    assists: number | null;
};

export type BoxScore = { game_id: string; team_id: string; players: BoxScorePlayer[] };

// The real box score of a played game. Never ask for a game that is not played.
export async function getBoxScore(teamId: string, gameId: string, signal?: AbortSignal): Promise<BoxScore> {
    const response = await request(routes.boxScore(teamId, gameId), { signal });
    return response.json();
}
