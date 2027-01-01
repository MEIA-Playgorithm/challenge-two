"""Prepare the data: write the clean tables and the feature tables to the database.

Run it from the backend folder: python src/prepare.py. The ML service must run, because it gives the chances to play.
"""

from dotenv import load_dotenv

from ai.ml_client import MlClient
from config import load_game_data_schema, load_rotation_settings
from preparation.preparation_service import PreparationService
from preparation.raw_data_repository import RawDataRepository
from settings import load_settings


def main() -> None:
    load_dotenv()
    settings = load_settings()
    schema = load_game_data_schema(settings.config_file)
    service = PreparationService(
        schema,
        RawDataRepository(settings.data_dir),
        settings.database,
        load_rotation_settings(settings.config_file).weights,
        MlClient(settings.ml_url),
    )
    for table in service.prepare().tables:
        print(f"{table.name}: {table.rows} rows")


if __name__ == "__main__":
    main()
