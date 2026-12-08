import { useEffect, useState } from "react";
import { getBoxScore, type BoxScore } from "../api/season";

// Loads the real box score of a played game. Use it only for a game that is played.
const useBoxScore = (teamId: string, gameId: string) => {
    const [boxScore, setBoxScore] = useState<BoxScore>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        setBoxScore(undefined);
        setLoading(true);
        setError(undefined);
        getBoxScore(teamId, gameId, controller.signal)
            .then((loaded) => {
                if (controller.signal.aborted) return;
                setBoxScore(loaded);
                setLoading(false);
            })
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                setError(err.message);
                setLoading(false);
            });
        return () => controller.abort();
    }, [teamId, gameId]);

    return { boxScore, loading, error };
};

export default useBoxScore;
