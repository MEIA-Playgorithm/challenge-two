import { useEffect, useState } from "react";
import { getPlanningCriteria, type PlanningCriteria } from "../api/planning";

// Loads the criteria, the presets and the correlations once.
const usePlanningCriteria = () => {
    const [criteria, setCriteria] = useState<PlanningCriteria>();
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        getPlanningCriteria(controller.signal)
            .then((loaded) => {
                if (!controller.signal.aborted) setCriteria(loaded);
            })
            .catch((err: Error) => {
                if (!controller.signal.aborted) setError(err.message);
            });
        return () => controller.abort();
    }, []);

    return { criteria, error };
};

export default usePlanningCriteria;
