import { useEffect, useState } from "react";
import { getMinutes, type Lock, type MinutesResponse } from "../api/planning";

const DELAY_MS = 250;

// Asks the backend to plan the minutes. It waits for the players (ready) and a short time after each change
// of the comparisons or the locks. The last plan of the same game stays on screen while the next one loads.
// A plan of another team or game is never returned.
const useMinutes = (teamId: string, gameId: string, ready: boolean, comparisons: number[][] | undefined, locks: Record<string, Lock>) => {
    const key = `${teamId}/${gameId}`;
    const inputKey = `${key}/${JSON.stringify([comparisons, locks])}`;
    const [loaded, setLoaded] = useState<{ key: string; inputKey: string; response: MinutesResponse }>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        if (!comparisons || !ready) return;
        const controller = new AbortController();
        setLoading(true);
        const timer = setTimeout(() => {
            getMinutes(teamId, gameId, comparisons, locks, controller.signal)
                .then((response) => {
                    if (controller.signal.aborted) return;
                    setLoaded({ key, inputKey, response });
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
    }, [teamId, gameId, key, ready, comparisons, locks, inputKey]);

    // fresh: the plan answers the current inputs. Otherwise it is the last one of the same game.
    return { response: loaded?.key === key ? loaded.response : undefined, fresh: loaded?.inputKey === inputKey, loading, error };
};

export default useMinutes;
