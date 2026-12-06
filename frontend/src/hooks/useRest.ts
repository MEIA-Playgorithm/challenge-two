import { useEffect, useState } from "react";
import { getRest, type Lock, type RestResponse } from "../api/planning";

const DELAY_MS = 250;

// Asks the backend for the rest plan over the next games. It has the same inputs as useMinutes: the comparisons and the locks.
// The last answer of the same game stays on screen while the next one loads.
const useRest = (teamId: string, gameId: string, ready: boolean, comparisons: number[][] | undefined, locks: Record<string, Lock>) => {
    const key = `${teamId}/${gameId}`;
    const inputKey = `${key}/${JSON.stringify([comparisons, locks])}`;
    const [loaded, setLoaded] = useState<{ key: string; inputKey: string; response: RestResponse }>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        if (!comparisons || !ready) return;
        const controller = new AbortController();
        setLoading(true);
        const timer = setTimeout(() => {
            getRest(teamId, gameId, comparisons, locks, controller.signal)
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

    return { response: loaded?.key === key ? loaded.response : undefined, fresh: loaded?.inputKey === inputKey, loading, error };
};

export default useRest;
