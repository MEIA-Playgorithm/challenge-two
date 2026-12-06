import { useEffect, useState } from "react";
import { getPlanningCorrelations, type Correlations } from "../api/planning";

// Loads the correlations of the criteria in the background. It is slow (about 2 minutes), so it starts only
// when "start" is true for the first time, and nothing waits for it.
const usePlanningCorrelations = (start: boolean) => {
    const [started, setStarted] = useState(false);
    const [correlations, setCorrelations] = useState<Correlations>();
    const [failed, setFailed] = useState(false);

    useEffect(() => {
        if (start) setStarted(true);
    }, [start]);

    useEffect(() => {
        if (!started) return;
        const controller = new AbortController();
        getPlanningCorrelations(controller.signal)
            .then((loaded) => {
                if (!controller.signal.aborted) setCorrelations(loaded);
            })
            .catch(() => {
                if (!controller.signal.aborted) setFailed(true);
            });
        return () => controller.abort();
    }, [started]);

    return { correlations, failed };
};

export default usePlanningCorrelations;
