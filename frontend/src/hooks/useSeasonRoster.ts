import { useEffect, useState } from "react";
import { getSeasonRoster, type SeasonRoster } from "../api/season";

// Loads the real roster of one team before a date. It keeps the old roster while the next one loads.
const useSeasonRoster = (teamId: string, before: string) => {
    const [roster, setRoster] = useState<SeasonRoster>();
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        setLoading(true);
        setError(undefined);
        getSeasonRoster(teamId, before, controller.signal)
            .then((loaded) => {
                if (controller.signal.aborted) return;
                setRoster(loaded);
                setLoading(false);
            })
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                setError(err.message);
                setLoading(false);
            });
        return () => controller.abort();
    }, [teamId, before]);

    return { roster, loading, error };
};

export type RosterState = ReturnType<typeof useSeasonRoster>;

export default useSeasonRoster;
