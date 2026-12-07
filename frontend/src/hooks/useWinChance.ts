import { useEffect, useState } from "react";
import { getWinChance, type WinChance } from "../api/season";

// Loads the real win chance of the team in one game.
const useWinChance = (teamId: string, gameId: string) => {
    const [winChance, setWinChance] = useState<WinChance>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        setWinChance(undefined);
        setLoading(true);
        setError(undefined);
        getWinChance(teamId, gameId, controller.signal)
            .then((loaded) => {
                if (controller.signal.aborted) return;
                setWinChance(loaded);
                setLoading(false);
            })
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                setError(err.message);
                setLoading(false);
            });
        return () => controller.abort();
    }, [teamId, gameId]);

    return { winChance, loading, error };
};

export default useWinChance;
