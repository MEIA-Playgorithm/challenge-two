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
    }


def test_contract_example(client: TestClient) -> None:
    body = client.post("/genetic-algorithm", json=example_request()).json()

    assert body["choices"] == {"a": "play", "b": "bench"}
    assert body["value"] == 5.0
    assert body["feasible"] is True
    assert body["history"][-1] == 5.0
    assert len(body["history"]) == 300


def test_same_request_same_answer(client: TestClient) -> None:
    first = client.post("/genetic-algorithm", json=example_request())
    second = client.post("/genetic-algorithm", json=example_request())

    assert first.json() == second.json()


def test_infeasible_problem(client: TestClient) -> None:
    request = example_request()
    request["limits"] = [{"resource": "minutes", "lower": 30}]

    assert client.post("/genetic-algorithm", json=request).json()["feasible"] is False


def test_unknown_resource_is_400(client: TestClient) -> None:
    request = example_request()
    request["limits"] = [{"resource": "unknown", "upper": 1}]

    assert client.post("/genetic-algorithm", json=request).status_code == 400


def test_nan_is_422(client: TestClient) -> None:
    text = json.dumps(example_request()).replace('"value": 5', '"value": NaN')

    response = client.post("/genetic-algorithm", content=text, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
