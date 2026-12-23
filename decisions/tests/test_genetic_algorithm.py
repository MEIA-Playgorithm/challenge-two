import json
import math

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


def test_history_is_null_without_a_valid_choice(client: TestClient) -> None:
    request = example_request()
    request["limits"] = [{"resource": "minutes", "lower": 30}]

    assert client.post("/genetic-algorithm", json=request).json()["history"] == [None] * 300


def knapsack(value_unit: float, use_unit: float) -> dict:
    """12 items that do not all fit: each one is left out, taken or taken twice."""
    items = []
    for i in range(12):
        # Square roots: no 2 different choices have exactly the same fitness, so rounding cannot break a tie.
        value, weight = math.sqrt(3 + i), 2 + i * 5 % 9
        options = [
            option("no", 0),
            option("one", value * value_unit, weight=weight * use_unit),
            option("two", 1.5 * value * value_unit, weight=2 * weight * use_unit),
        ]
        items.append({"name": str(i), "options": options})
    return {"items": items, "limits": [{"resource": "weight", "lower": 30 * use_unit, "upper": 30 * use_unit}]}


def test_the_units_of_the_values_and_of_the_resources_change_nothing(client: TestClient) -> None:
    plain = client.post("/genetic-algorithm", json=knapsack(1, 1)).json()

    assert plain["feasible"] is True
    for value_unit, use_unit in ((1000, 1), (1, 1000)):
        scaled = client.post("/genetic-algorithm", json=knapsack(value_unit, use_unit)).json()
        assert scaled["choices"] == plain["choices"]


def test_unknown_resource_is_400(client: TestClient) -> None:
    request = example_request()
    request["limits"] = [{"resource": "unknown", "upper": 1}]

    assert client.post("/genetic-algorithm", json=request).status_code == 400


def test_nan_is_422(client: TestClient) -> None:
    text = json.dumps(example_request()).replace('"value": 5', '"value": NaN')

    response = client.post("/genetic-algorithm", content=text, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
