import json

from fastapi.testclient import TestClient


def option(name: str, value: float, **uses: float) -> dict:
    return {"name": name, "value": value, "uses": uses}


def example_request() -> dict:
    return {
        "items": [
            {"name": "a", "options": [option("bench", 0), option("play", 5, minutes=10, players=1)]},
            {"name": "b", "options": [option("bench", 0), option("play", 3, minutes=10, players=1)]},
        ],
        "limits": [{"resource": "minutes", "lower": 10, "upper": 10}, {"resource": "players", "upper": 1}],
        "settings": {
            "population": 40,
            "generations": 60,
            "tournament": 3,
            "elites": 2,
            "mutation_rate": 0.3,
            "penalty": 100,
            "seed": 42,
        },
    }


def test_contract_example(client: TestClient) -> None:
    body = client.post("/genetic-algorithm", json=example_request()).json()
    assert body["choices"] == {"a": "play", "b": "bench"}
    assert body["objective"] == 5.0
    assert body["feasible"] is True
    assert len(body["history"]) == 60


def test_same_seed_same_answer(client: TestClient) -> None:
    first = client.post("/genetic-algorithm", json=example_request()).json()
    second = client.post("/genetic-algorithm", json=example_request()).json()
    first.pop("seconds")
    second.pop("seconds")
    assert first == second


def test_infeasible_problem(client: TestClient) -> None:
    request = example_request()
    request["limits"] = [{"resource": "minutes", "lower": 30}]
    body = client.post("/genetic-algorithm", json=request).json()
    assert body["feasible"] is False


def test_bad_request_is_400(client: TestClient) -> None:
    request = example_request()
    request["limits"] = [{"resource": "unknown", "upper": 1}]
    assert client.post("/genetic-algorithm", json=request).status_code == 400
    request = example_request()
    request["settings"]["elites"] = 40
    assert client.post("/genetic-algorithm", json=request).status_code == 400


def test_nan_is_422(client: TestClient) -> None:
    text = json.dumps(example_request()).replace('"value": 5', '"value": NaN')
    response = client.post("/genetic-algorithm", content=text, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert client.post("/genetic-algorithm", json={"items": "x"}).status_code == 422
