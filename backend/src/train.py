"""Train the models that the app uses. The ML service does the work.

Run it from the backend folder: python src/train.py. The ML service must run (see ML_URL).
"""

from dotenv import load_dotenv

from ai.ml_client import MlClient
from ai.training.training_service import TrainingService
from config import load_game_data_schema, load_split_seasons, load_training_specs
from settings import load_settings


def main() -> None:
    load_dotenv()
    settings = load_settings()
    schema = load_game_data_schema(settings.config_file)
    seasons = load_split_seasons(settings.config_file)
    ml_client = MlClient(settings.ml_url)
    training_service = TrainingService(ml_client, schema, seasons)
    for spec in load_training_specs(settings.config_file):
        summary = training_service.train(spec)
        print(f"{spec.name} ({spec.model} on {spec.data})")
        print(f"  validation: {summary['validation']}")
        print(f"  test: {summary['test']}")


if __name__ == "__main__":
    main()
