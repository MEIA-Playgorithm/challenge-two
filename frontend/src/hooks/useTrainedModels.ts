import { useEffect, useState } from "react";
import { getTrainedModels, type TrainedModel } from "../api/models";

// Loads the trained models. A missing list (404) is not an error: the page shows how to train.
const useTrainedModels = () => {
    const [models, setModels] = useState<TrainedModel[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string>();

    useEffect(() => {
        const controller = new AbortController();
        getTrainedModels(controller.signal)
            .then((loaded) => {
                setModels(loaded);
                setLoading(false);
            })
            .catch((err: Error) => {
                if (controller.signal.aborted) return;
                if (!err.message.includes("404")) setError(err.message);
                setLoading(false);
            });
        return () => controller.abort();
    }, []);

    return { models, loading, error };
};

// "2024" becomes "2024-25".
export const seasonLabel = (start: number) => `${start}-${String((start + 1) % 100).padStart(2, "0")}`;

// "logistic_regression" becomes "Logistic regression".
export const techniqueLabel = (technique: string) => {
    const text = technique.replace(/_/g, " ");
    return text.charAt(0).toUpperCase() + text.slice(1);
};

export default useTrainedModels;
