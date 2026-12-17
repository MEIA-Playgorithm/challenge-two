"""Prepare the data: write the clean tables and the feature tables to the database. Run it from the backend folder: python src/prepare.py."""

from dotenv import load_dotenv

from config import load_data_view_settings, load_game_data_schema, load_rotation_settings
from preparation.preparation_service import PreparationService
from preparation.raw_data_repository import RawDataRepository
from settings import load_settings


def main() -> None:
    load_dotenv()
    settings = load_settings()
    schema = load_game_data_schema(settings.config_file)
    service = PreparationService(
        schema,
        load_data_view_settings(settings.config_file),
        RawDataRepository(settings.data_dir),
        settings.database,
        load_rotation_settings(settings.config_file).weights,
    )
    for table in service.prepare().tables:
        print(f"{table.name}: {table.rows} rows")


if __name__ == "__main__":
    main()
