import { useEffect, useState } from "react";
import { getExpectedWins, type ExpectedWins } from "../api/season";

// The exact probability under this value is left out of the chart.
const MIN_SHARE = 0.005;

// Loads the spread of the final wins for the next game, and derives the values to draw.
// With no game id (the season is over) it calls nothing.
const useExpectedWins = (teamId: string, gameId: string | undefined) => {
    const [loaded, setLoaded] = useState<{ gameId: string; wins: ExpectedWins }>();
    const [failed, setFailed] = useState<{ gameId: string; message: string }>();

    useEffect(() => {
        if (gameId === undefined) return;
        const controller = new AbortController();
        getExpectedWins(teamId, gameId, controller.signal)
            .then((wins) => {
                if (!controller.signal.aborted) setLoaded({ gameId, wins });
            })
            .catch((err: Error) => {
                if (!controller.signal.aborted) setFailed({ gameId, message: err.message });
            });
        return () => controller.abort();
    }, [teamId, gameId]);

    const wins = loaded !== undefined && loaded.gameId === gameId ? loaded.wins : undefined;
    const error = failed !== undefined && failed.gameId === gameId ? failed.message : undefined;
    if (wins === undefined) return { wins, error, loading: gameId !== undefined && error === undefined };

    const bars = wins.distribution.filter((item) => item.exact > MIN_SHARE);
    const expected = Math.round(wins.mean);
    const total = wins.games_played + wins.games_left;
    return {
        wins,
        error,
        loading: false,
        bars,
        top: Math.max(...bars.map((item) => Math.max(item.exact, item.simulated))),
        recordSoFar: `${wins.wins_so_far}-${wins.games_played - wins.wins_so_far}`,
        expectedRecord: `${expected}-${total - expected}`,
        gapPoints: wins.max_difference * 100,
        next: wins.games.slice(0, 5),
    };
};

export default useExpectedWins;
