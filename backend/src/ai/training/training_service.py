from ai.ml_client import MlClient
from ai.training.training import SplitSeasons, TrainingSpec
from config import GameDataSchema, split_request, table_columns


class TrainingService:
    """Send the training of a model to the ML service and read the stored models from it."""

    def __init__(self, ml_client: MlClient, schema: GameDataSchema, seasons: SplitSeasons) -> None:
        self._ml = ml_client
        self._schema = schema
        self._seasons = seasons

    def train(self, spec: TrainingSpec) -> dict:
        return self._ml.train(
            {
                "name": spec.name,
                "table": spec.data,
                "features": table_columns(spec.data, self._schema),
                "target": spec.target,
                "technique": spec.model,
                "parameters": spec.parameters,
                "split": split_request(self._seasons),
            }
        )

    def list_models(self) -> list[dict]:
        return self._ml.list_models()

    def get_model(self, name: str) -> dict:
        return self._ml.get_model(name)
