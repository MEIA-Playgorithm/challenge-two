from ai.ml_client import MlClient
from ai.training.training import SplitSeasons, TrainingSpec
from config import GameDataSchema, split_request, table_columns
from errors import InvalidDataError


class TrainingService:
    """Send the training of a model to the ML service and read the stored models from it."""

    def __init__(self, ml_client: MlClient, schema: GameDataSchema, seasons: SplitSeasons) -> None:
        self._ml = ml_client
        self._schema = schema
        self._seasons = seasons

    def train(self, spec: TrainingSpec) -> dict:
        columns = table_columns(spec.data, self._schema)
        unknown = [feature for feature in spec.features if feature not in columns]
        if unknown:
            raise InvalidDataError(f"{spec.data} has no model columns {unknown}")
        return self._ml.train(
            {
                "name": spec.name,
                "table": spec.data,
                "features": spec.features or columns,
                "target": spec.target,
                "technique": spec.model,
                "parameters": spec.parameters,
                "split": split_request(self._seasons, spec.first_season, spec.exclude_seasons),
            }
        )

    def list_models(self) -> list[dict]:
        return self._ml.list_models()

    def get_model(self, name: str) -> dict:
        return self._ml.get_model(name)
