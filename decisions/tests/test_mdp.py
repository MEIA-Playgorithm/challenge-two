import pytest
from fastapi.testclient import TestClient


def action(reward: float, **chances: float) -> dict:
    return {"reward": reward, "next": chances}


def test_contract_example(client: TestClient) -> None:
    states = {
        "game 1": {"push": action(0, won=0.6, lost=0.4), "rest": action(0, won=0.5, lost=0.5)},
        "won": {"finish": action(1)},
        "lost": {},
    }

    body = client.post("/mdp", json={"start": "game 1", "states": states}).json()

    assert body == {"policy": {"game 1": "push", "won": "finish"}, "values": {"game 1": 0.6, "won": 1.0, "lost": 0.0}}


def test_example_solved_by_hand(client: TestClient) -> None:
    # b: safe = 2, risk = 0.5 * 6 = 3. a: stop = 4, go = 1 + 3 = 4. The first action wins the tie.
    states = {
        "a": {"stop": action(4), "go": action(1, b=1.0)},
        "b": {"safe": action(2), "risk": action(0, c=0.5, end=0.5)},
        "c": {"cash": action(6)},
        "end": {},
        "not reached": {"x": action(9)},
    }

    body = client.post("/mdp", json={"start": "a", "states": states}).json()

    assert body["policy"] == {"a": "stop", "b": "risk", "c": "cash"}
    assert body["values"] == {"a": 4.0, "b": 3.0, "c": 6.0, "end": 0.0}


@pytest.mark.parametrize(
    "states",
    [
        {"a": {"go": action(0, b=1.0)}, "b": {"back": action(0, a=1.0)}},  # A loop.
        {"a": {"go": action(0, missing=1.0)}},  # An unknown state.
        {"a": {"go": action(0, b=0.5)}, "b": {}},  # Chances that do not add up to 1.
    ],
)
def test_bad_problem_is_400(client: TestClient, states: dict) -> None:
    assert client.post("/mdp", json={"start": "a", "states": states}).status_code == 400


def test_infinity_is_422(client: TestClient) -> None:
    text = '{"start": "a", "states": {"a": {"go": {"reward": Infinity, "next": {}}}}}'

    response = client.post("/mdp", content=text, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
