import { useEffect, useState } from "react";
import { getSeasonGames, type SeasonGame } from "../api/season";

// Loads the real games and results of one team. The page must remount when the team changes (key).
const useSeasonGames = (teamId: string) => {
    const [games, setGames] = useState<SeasonGame[]>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        getSeasonGames(teamId, controller.signal)
            .then((loaded) => setGames(loaded.games))
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                setError(err.message);
            });
        return () => controller.abort();
    }, [teamId]);

    return { games, loading: games === undefined && error === undefined, error };
};

export default useSeasonGames;
