"""Train every model of the config file and activate the new versions.

Run it from the backend folder: python src/train.py. The ML service (see ML_URL) and the database must run, and the
feature tables must be filled (python src/prepare.py).
"""

from dotenv import load_dotenv

from ai.ml_client import MlClient
from ai.training.model_repository import ModelRepository
from ai.training.training_service import TrainingService
from config import load_game_data_schema, load_rotation_settings, load_split_seasons, load_training_specs
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService
from settings import load_settings


def main() -> None:
    load_dotenv()
    settings = load_settings()
    specs = load_training_specs(settings.config_file)
    repository = ModelRepository(settings.database)
    service = TrainingService(
        MlClient(settings.ml_url),
        repository,
        specs,
        load_game_data_schema(settings.config_file),
        load_split_seasons(settings.config_file),
        settings.database,
        load_rotation_settings(settings.config_file).weights,
        RawDataService(load_game_data_schema(settings.config_file), RawDataRepository(settings.data_dir)),
    )
    for spec in specs:
        trained = service.train(spec.name)
        repository.activate(spec.name, trained.version)
        print(f"{spec.name} version {trained.version} ({spec.algorithm} on {spec.data}): activated")
        print(f"  validation: {trained.validation}")
        print(f"  test: {trained.test}")


if __name__ == "__main__":
    main()
