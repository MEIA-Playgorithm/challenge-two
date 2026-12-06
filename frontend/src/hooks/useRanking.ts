import { useEffect, useState } from "react";
import { getRanking, type Lock, type Ranking } from "../api/planning";

const DELAY_MS = 250;

// Asks the backend to rank the players. It waits for the players (ready) and a short time after each change
// of the comparisons or the locks. The last ranking of the same game stays on screen while the next one loads.
// A ranking of another team or game is never returned.
const useRanking = (teamId: string, gameId: string, ready: boolean, comparisons: number[][] | undefined, locks: Record<string, Lock>) => {
    const key = `${teamId}/${gameId}`;
    const inputKey = `${key}/${JSON.stringify([comparisons, locks])}`;
    const [loaded, setLoaded] = useState<{ key: string; inputKey: string; ranking: Ranking }>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        if (!comparisons || !ready) return;
        const controller = new AbortController();
        setLoading(true);
        const timer = setTimeout(() => {
            getRanking(teamId, gameId, comparisons, locks, controller.signal)
                .then((ranking) => {
                    if (controller.signal.aborted) return;
                    setLoaded({ key, inputKey, ranking });
                    setError(undefined);
                    setLoading(false);
                })
                .catch((err: Error) => {
                    if (controller.signal.aborted) return;
                    setLoaded(undefined);
                    setError(err.message);
                    setLoading(false);
                });
        }, DELAY_MS);
        return () => {
            clearTimeout(timer);
            controller.abort();
        };
    }, [teamId, gameId, key, inputKey, ready, comparisons, locks]);

    // fresh: the ranking answers the current comparisons and locks. Otherwise it is the last one of the same game.
    return { ranking: loaded?.key === key ? loaded.ranking : undefined, fresh: loaded?.inputKey === inputKey, loading, error };
};

export default useRanking;
