from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from conftest import FIXTURE_RAW, SCHEMA, TEST_DATABASE, FakeDecisionsClient, FakeMlClient, make_settings
from data.table_service import TableService
from errors import InvalidDataError
from main import create_app
from preparation.raw_data_repository import RawDataRepository
from preparation.raw_data_service import RawDataService

PLAYERS = Path(SCHEMA.players_file)
HEADER = "personId,firstName,lastName,birthDate,guard,forward,center\n"


def make_players_client(tmp_path: Path, body: str) -> TestClient:
    data_dir = tmp_path / "data"
    (data_dir / PLAYERS.parent).mkdir(parents=True)
    (data_dir / PLAYERS).write_text(HEADER + body, encoding="utf-8")
    return TestClient(create_app(make_settings(data_dir), FakeMlClient(), FakeDecisionsClient()))


def test_raw_tables_are_listed_without_reading_files(tmp_path: Path) -> None:
    client = TestClient(create_app(make_settings(tmp_path / "no-data"), FakeMlClient(), FakeDecisionsClient()))

    response = client.get("/data/raw")

    assert response.status_code == 200
    tables = response.json()
    assert [table["name"] for table in tables] == ["games", "team_statistics", "player_statistics", "players"]
    assert tables[3]["file"] == SCHEMA.players_file
    assert tables[3]["columns"][0] == {"name": "personId", "dtype": "str"}
    assert len(tables[0]["columns"]) == len(SCHEMA.raw_games)


def test_summary_counts_rows_and_missing_values(tmp_path: Path) -> None:
    client = make_players_client(tmp_path, "1,A,,,1,0,0\n2,B,,,1,0,0\n3,C,X,,1,0,\n4,D,Y,,1,0,0\n")

    response = client.get("/data/raw/players/summary")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "players"
    assert body["row_count"] == 4
    columns = {column["name"]: column for column in body["columns"]}
    assert columns["lastName"]["missing_count"] == 2
    assert columns["lastName"]["missing_share"] == 0.5
    assert columns["center"]["missing_count"] == 1
    assert columns["personId"]["missing_share"] == 0


def test_rows_are_paged_in_file_order_and_nan_becomes_null(tmp_path: Path) -> None:
    client = make_players_client(tmp_path, "1,A,,,1,0,0\n2,B,Y,,1,0,\n3,C,Z,,1,0,0\n")

    response = client.get("/data/raw/players/rows", params={"limit": 2, "offset": 0})

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 0
    assert body["columns"] == list(SCHEMA.raw_players)
    assert body["rows"] == [["1", "A", None, None, 1.0, 0.0, 0.0], ["2", "B", "Y", None, 1.0, 0.0, None]]
    last = client.get("/data/raw/players/rows", params={"limit": 2, "offset": 2}).json()
    assert last["rows"] == [["3", "C", "Z", None, 1.0, 0.0, 0.0]]


def test_rows_with_an_invalid_limit_or_offset_return_422(client: TestClient) -> None:
    assert client.get("/data/raw/players/rows", params={"limit": 501}).status_code == 422
    assert client.get("/data/raw/players/rows", params={"offset": -1}).status_code == 422


def test_unknown_table_returns_404(client: TestClient) -> None:
    assert client.get("/data/raw/unknown/summary").status_code == 404
    assert client.get("/data/raw/unknown/rows").status_code == 404


def test_missing_file_returns_422(tmp_path: Path) -> None:
    client = TestClient(create_app(make_settings(tmp_path / "no-data"), FakeMlClient(), FakeDecisionsClient()))

    response = client.get("/data/raw/games/summary")

    assert response.status_code == 422
    assert SCHEMA.games_file in response.json()["detail"]


def test_fixture_summary_has_the_file_row_count(client: TestClient) -> None:
    lines = (FIXTURE_RAW / SCHEMA.games_file).read_text(encoding="utf-8").splitlines()

    assert client.get("/data/raw/games/summary").json()["row_count"] == len(lines) - 1


class CountingRepository(RawDataRepository):
    def __init__(self, data_dir: Path) -> None:
        super().__init__(data_dir)
        self.reads = 0

    def read(self, relative_path: str, schema: dict[str, str]) -> pd.DataFrame:
        self.reads += 1
        return super().read(relative_path, schema)


def make_table_service(repository: RawDataRepository) -> TableService:
    raw_data = RawDataService(SCHEMA, repository)
    return TableService(SCHEMA, repository, raw_data, TEST_DATABASE)


def write_players(data_dir: Path, body: str) -> None:
    (data_dir / PLAYERS.parent).mkdir(parents=True, exist_ok=True)
    (data_dir / PLAYERS).write_text(HEADER + body, encoding="utf-8")


def test_a_table_is_read_once_for_summary_and_rows(tmp_path: Path) -> None:
    write_players(tmp_path, "1,A,B,1,0,0\n")
    repository = CountingRepository(tmp_path)
    service = make_table_service(repository)

    service.raw_summary("players")
    service.raw_rows("players", 10, 0)

    assert repository.reads == 1


def test_a_failed_read_is_not_cached(tmp_path: Path) -> None:
    repository = CountingRepository(tmp_path)
    service = make_table_service(repository)

    with pytest.raises(InvalidDataError):
        service.raw_rows("players", 10, 0)
    write_players(tmp_path, "1,A,B,1,0,0\n")

    assert service.raw_rows("players", 10, 0).total == 1
    assert repository.reads == 2


def test_a_bad_float_cell_returns_422(tmp_path: Path) -> None:
    client = make_players_client(tmp_path, "1,A,B,,tall,0,0\n")

    assert client.get("/data/raw/players/rows").status_code == 422


def test_rows_with_limit_zero_return_422(client: TestClient) -> None:
    assert client.get("/data/raw/players/rows", params={"limit": 0}).status_code == 422


def test_catalogue_lists_sources_and_files_and_marks_training_tables(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    write_players(data_dir, "1,A,B,1,0,0\n")
    other = data_dir / "other_source" / "nested"
    other.mkdir(parents=True)
    (other / "b.csv").write_text("x,y\n1,2\n", encoding="utf-8")
    (other / "a.csv").write_bytes(b"")
    (other / "notes.txt").write_text("ignored", encoding="utf-8")
    client = TestClient(create_app(make_settings(data_dir), FakeMlClient(), FakeDecisionsClient()))

    response = client.get("/data/catalogue")

    assert response.status_code == 200
    sources = response.json()
    assert [source["name"] for source in sources] == [PLAYERS.parts[0], "other_source"]
    players = sources[0]["files"][0]
    assert players["path"] == SCHEMA.players_file
    assert players["column_count"] == 7
    assert players["table"] == "players"
    assert players["size_bytes"] == sources[0]["size_bytes"]
    assert [(f["path"], f["column_count"], f["table"]) for f in sources[1]["files"]] == [
        ("other_source/nested/a.csv", 0, None),
        ("other_source/nested/b.csv", 2, None),
    ]
