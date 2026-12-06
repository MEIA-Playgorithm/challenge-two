import { request } from "./request";
import { routes } from "./routes";

// Metrics are numbers by name. Classification: accuracy, log_loss, brier_score, roc_auc.
// Regression: mean_mae and mae_<target>, rmse_<target>, r2_<target>.
export type ModelMetrics = Record<string, number>;

export type TrainedModel = {
    name: string;
    table: string;
    features: string[];
    target: string[];
    technique: string;
    parameters: Record<string, number | string | null>;
    task: "classification" | "regression";
    rows: { train: number; validation: number; test: number };
    split: { column: string; validation: number; test: number };
    validation: ModelMetrics;
    test: ModelMetrics;
};

// The models that the ML service trained. The backend answers 404 before the first training.
export async function getTrainedModels(signal?: AbortSignal): Promise<TrainedModel[]> {
    const response = await request(routes.trainedModels, { signal });
    return response.json();
}
