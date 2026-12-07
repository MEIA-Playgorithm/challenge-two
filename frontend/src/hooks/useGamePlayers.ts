import { useEffect, useState } from "react";
import { getGamePlayers, type GamePlayers } from "../api/season";

// Loads the players of one team before one game, with their predictions. The first call can take about a minute.
const useGamePlayers = (teamId: string, gameId: string) => {
    const [players, setPlayers] = useState<GamePlayers>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        setPlayers(undefined);
        setLoading(true);
        setError(undefined);
        getGamePlayers(teamId, gameId, controller.signal)
            .then((loaded) => {
                if (controller.signal.aborted) return;
                setPlayers(loaded);
                setLoading(false);
            })
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                setError(err.message);
                setLoading(false);
            });
        return () => controller.abort();
    }, [teamId, gameId]);

    return { players, loading, error };
};

export default useGamePlayers;
