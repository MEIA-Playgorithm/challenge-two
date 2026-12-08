import { useEffect, useState } from "react";
import { getPredictionErrors, type PredictionErrors } from "../api/season";

// Loads the prediction errors of the season. The first call takes about 3 minutes, so it starts only when
// "start" is true for the first time.
const useSeasonPredictionErrors = (teamId: string, start: boolean) => {
    const [started, setStarted] = useState(false);
    const [errors, setErrors] = useState<PredictionErrors>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        if (start) setStarted(true);
    }, [start]);

    useEffect(() => {
        if (!started) return;
        const controller = new AbortController();
        getPredictionErrors(teamId, controller.signal)
            .then((loaded) => {
                if (!controller.signal.aborted) setErrors(loaded);
            })
            .catch((err: Error) => {
                if (!controller.signal.aborted) setError(err.message);
            });
        return () => controller.abort();
    }, [teamId, started]);

    return { errors, error };
};

export type PredictionErrorsState = ReturnType<typeof useSeasonPredictionErrors>;

export default useSeasonPredictionErrors;
