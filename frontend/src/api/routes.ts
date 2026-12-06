import type { TableGroup } from "./data";

// Every backend route the frontend calls, written out in full.
// The base URL comes from VITE_API_URL (see config/env.ts).
export const routes = {
    health: "/health",
    trainedModels: "/training/models",
    seasonGames: (teamId: string) => `/season/${encodeURIComponent(teamId)}/games`,
    seasonRoster: (teamId: string, before: string) => `/season/${encodeURIComponent(teamId)}/roster?before=${encodeURIComponent(before)}`,
    winChance: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/win-chance/${encodeURIComponent(gameId)}`,
    gamePlayers: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/players`,
    boxScore: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/box-score`,
    predictionErrors: (teamId: string) => `/season/${encodeURIComponent(teamId)}/prediction-errors`,
    expectedWins: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/expected-wins`,
    planningCriteria: "/planning/criteria",
    planningCorrelations: "/planning/correlations",
    gameRanking: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/ranking`,
    gameMinutes: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/minutes`,
    gameSubstitutions: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/substitutions`,
    gameEvaluation: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/evaluation`,
    gameRest: (teamId: string, gameId: string) => `/season/${encodeURIComponent(teamId)}/games/${encodeURIComponent(gameId)}/rest`,
    dataCatalogue: "/data/catalogue",
    rawTables: "/data/raw",
    tableSummary: (group: TableGroup, name: string) => `/data/${group}/${encodeURIComponent(name)}/summary`,
    tableRows: (group: TableGroup, name: string) => `/data/${group}/${encodeURIComponent(name)}/rows`,
};
