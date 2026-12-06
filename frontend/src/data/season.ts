// Season data. The games and their results come from the backend (real 2025-26 games).
// The players come from the backend for each game (see hooks/season/predict.ts).

import type { SeasonGame } from "../api/season";
import { teamName } from "../config/teams";

export type Position = "G" | "F" | "C";

export type Player = {
    id: number;
    // The id as the backend sends it.
    playerId: string;
    name: string;
    position: Position;
    // Age in years. It is null when the backend does not know it.
    age: number | null;
    // Averages of the last 10 games before the game. A missing value is 0.
    minutes: number;
    points: number;
    rebounds: number;
    assists: number;
    // Points of margin the player adds to a lineup. A lineup of 5 players shares the team margin.
    lineupCoefficient: number;
};

export type Opponent = { id: string; name: string; code: string };

// id is the number of the game in the season. gameId is the real NBA game id.
export type Game = { id: number; gameId: string; date: string; home: boolean; opponent: Opponent };

export type Team = { id: string; name: string; games: Game[] };

// Three letters of the last word of the name, for example "Celtics" gives "CEL".
const codeOf = (name: string) => (name.split(" ").pop() ?? name).slice(0, 3).toUpperCase();

const opponentOf = (teamId: string): Opponent => ({ id: teamId, name: teamName(teamId), code: codeOf(teamName(teamId)) });

// The real games of the backend as games of the season.
export const toGames = (games: SeasonGame[]): Game[] =>
    games.map((game, i) => ({ id: i + 1, gameId: game.game_id, date: game.date, home: game.home, opponent: opponentOf(game.opponent_id) }));

export const buildTeam = (teamId: string, games: Game[]): Team => ({ id: teamId, name: teamName(teamId), games });
