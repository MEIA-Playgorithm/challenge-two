import json
import math
import random

from fastapi.testclient import TestClient

from genetic_algorithm import (
    GENERATIONS,
    RUNS,
    Item,
    Limit,
    Option,
    chosen_options,
    distance_outside,
    local_search,
    solve,
    total_uses,
)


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
    # The best value of each generation, and the value after the local search.
    assert len(body["history"]) == RUNS * GENERATIONS + 1


def test_the_history_never_goes_down(client: TestClient) -> None:
    history = client.post("/genetic-algorithm", json=knapsack(1, 1)).json()["history"]

    valid = [value for value in history if value is not None]
    assert valid == sorted(valid)
    assert None not in history[len(history) - len(valid) :]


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

    assert client.post("/genetic-algorithm", json=request).json()["history"] == [None] * (RUNS * GENERATIONS)


def test_the_local_search_moves_minutes_between_2_items_when_the_total_is_exact() -> None:
    options = [Option(str(minutes), minutes, {"minutes": minutes}) for minutes in (0, 10, 20)]
    double = [Option(option.name, 2 * option.value, option.uses) for option in options]
    items = [Item("plain", options), Item("double", double), Item("also plain", options)]

    # Each item starts at 10 minutes. No single change keeps the total of 30.
    better = local_search(items, [Limit("minutes", 30, 30)], [1, 1, 1])

    assert better[1] == 2
    assert sum(better) == 3


def test_the_local_search_goes_inside_the_limits_first() -> None:
    options = [Option(str(minutes), -minutes, {"minutes": minutes}) for minutes in (0, 10, 20)]
    items = [Item(name, options) for name in ("a", "b", "c", "d")]

    # Every item must play 20 minutes, and that costs value. The start is 3 changes away.
    assert local_search(items, [Limit("minutes", 80, 80)], [2, 0, 1, 0]) == [2, 2, 2, 2]


def test_rounding_cannot_make_the_local_search_run_forever() -> None:
    # 0.4 + 0.1 and 0.7 + 0.3 are not exact in floating point, and both choices looked closer to the limits.
    items = [
        Item("a", [Option("only", 0.1, {"x": 0.4, "y": 0.1})]),
        Item("b", [Option("first", 0.1, {"x": 0.3, "y": 0.7}), Option("second", 0.0, {"x": 0.7, "y": 0.3})]),
    ]
    limits = [Limit("x", 0.5, 0.5), Limit("y", None, 0.3)]

    assert solve(items, limits).feasible is False


def test_the_local_search_never_leaves_the_limits() -> None:
    rng = random.Random(3)
    for _ in range(300):
        items = [
            Item(
                str(i),
                [
                    Option(str(j), rng.randrange(10) / 10, {"x": rng.randrange(10) / 10, "y": rng.randrange(10) / 10})
                    for j in range(4)
                ],
            )
            for i in range(4)
        ]
        start = [rng.randrange(4) for _ in items]
        x, y = total_uses(chosen_options(items, start), [Limit("x"), Limit("y")])
        limits = [Limit("x", x, x), Limit("y", None, y)]

        end = total_uses(chosen_options(items, local_search(items, limits, start)), limits)

        assert distance_outside(end, limits, {"x": 1, "y": 1}) == 0


def test_a_problem_with_1_valid_choice_is_solved(client: TestClient) -> None:
    play = [option(str(minutes), -minutes, minutes=minutes) for minutes in range(0, 40, 4)]
    items = [{"name": str(i), "options": play} for i in range(7)]
    request = {"items": items, "limits": [{"resource": "minutes", "lower": 252, "upper": 252}]}

    body = client.post("/genetic-algorithm", json=request).json()

    assert body["feasible"] is True
    assert set(body["choices"].values()) == {"36"}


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
