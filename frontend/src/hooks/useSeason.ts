import { useMemo, useState } from "react";
import type { SeasonGame } from "../api/season";
import { buildTeam, toGames, type Game, type Team } from "../data/season";
import type { Results } from "./season/status";

const replayKey = (teamId: string) => `playgorithm-season-replay-v1-${teamId}`;

// The saved number of games played. Any bad value gives 0, the start of the season.
const readReplay = (teamId: string, count: number): number => {
    try {
        const value = Number(window.localStorage.getItem(replayKey(teamId)));
        return Number.isInteger(value) && value >= 0 && value <= count ? value : 0;
    } catch {
        return 0;
    }
};

const saveReplay = (teamId: string, played: number) => {
    try {
        window.localStorage.setItem(replayKey(teamId), String(played));
    } catch {
        // The replay point is only a convenience. Ignore a storage error.
    }
};

// The real result of every game before the replay point. The ids of the games are their numbers in the season.
const playedResults = (games: SeasonGame[], played: number): Results => {
    const results: Results = {};
    games.slice(0, played).forEach((game, i) => {
        results[i + 1] = { us: game.team_score, them: game.opponent_score };
    });
    return results;
};

// The day after a date, as YYYY-MM-DD.
const dayAfter = (date: string): string => {
    const day = new Date(`${date}T00:00:00Z`);
    day.setUTCDate(day.getUTCDate() + 1);
    return day.toISOString().slice(0, 10);
};

export type Season = {
    team: Team;
    games: Game[];
    results: Results;
    wins: number;
    losses: number;
    gamesLeft: number;
    // The first game not played yet. It is undefined when the whole season is played.
    nextGame: Game | undefined;
    // The replay date: the date of the next game, or the day after the last game when the season is over.
    replayDate: string;
    // Show the real result of the next game.
    playNextGame: () => void;
    // Go back to the start of the season.
    restart: () => void;
    // Make this game the next game. An unknown id does nothing.
    replayFrom: (gameId: number) => void;
};

// The season of one team: games, results, record and the next game. The results come only from the backend.
// Games on or after the replay point count as not played. The point is saved in the browser for each team.
// The page must remount when the team changes (key), so the state starts from the new team.
const useSeason = (teamId: string, realGames: SeasonGame[]): Season => {
    const [team] = useState(() => buildTeam(teamId, toGames(realGames)));
    const [played, setPlayed] = useState(() => readReplay(teamId, realGames.length));
    const results = useMemo(() => playedResults(realGames, played), [realGames, played]);

    const change = (value: number) => {
        setPlayed(value);
        saveReplay(teamId, value);
    };

    const wins = Object.values(results).filter((result) => result.us > result.them).length;

    return {
        team,
        games: team.games,
        results,
        wins,
        losses: played - wins,
        gamesLeft: team.games.length - played,
        nextGame: team.games[played],
        replayDate: team.games[played]?.date ?? dayAfter(team.games[team.games.length - 1].date),
        playNextGame: () => change(Math.min(played + 1, team.games.length)),
        restart: () => change(0),
        replayFrom: (gameId) => {
            const index = team.games.findIndex((game) => game.id === gameId);
            if (index >= 0) change(index);
        },
    };
};

export default useSeason;
