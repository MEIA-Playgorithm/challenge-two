from fastapi.testclient import TestClient

LINEAR_PROGRAM = {
    "variables": ["a", "b", "c"],
    "maximize": {"a": 3.0, "b": 2.0, "c": 4.0},
    "constraints": [
        {"terms": {"a": 1, "b": 1, "c": 1}, "lower": 1, "upper": 2},
        {"terms": {"a": 1, "c": 1}, "upper": 1},
    ],
}


def test_ahp_weights_and_ratio(client: TestClient) -> None:
    response = client.post("/ahp", json={"comparisons": [[1, 5, 3], [0.2, 1, 0.5], [0.3333, 2, 1]]})
    assert response.status_code == 200
    body = response.json()
    assert [round(w, 2) for w in body["weights"]] == [0.65, 0.12, 0.23]
    assert abs(sum(body["weights"]) - 1) < 1e-9
    assert round(body["lambda_max"], 2) == 3.0
    assert body["consistency_ratio"] < 0.1
    assert body["consistent"] is True


def test_ahp_bad_matrix_is_400(client: TestClient) -> None:
    response = client.post("/ahp", json={"comparisons": [[1, 5], [1, 1]]})
    assert response.status_code == 400


def test_topsis_ranks_the_best_row_first(client: TestClient) -> None:
    body = {"matrix": [[20.0, 0.1], [15.0, 0.3]], "weights": [0.7, 0.3], "benefit": [True, False]}
    response = client.post("/topsis", json=body)
    assert response.status_code == 200
    assert response.json()["closeness"] == [1.0, 0.0]


def test_topsis_mismatched_lengths_is_400(client: TestClient) -> None:
    response = client.post("/topsis", json={"matrix": [[1, 2]], "weights": [1], "benefit": [True]})
    assert response.status_code == 400


def test_linear_program_optimal(client: TestClient) -> None:
    response = client.post("/linear-program", json=LINEAR_PROGRAM)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "optimal"
    assert body["objective"] == 6.0
    assert body["values"] == {"a": 0, "b": 1, "c": 1}


def test_linear_program_infeasible(client: TestClient) -> None:
    body = {**LINEAR_PROGRAM, "constraints": [{"terms": {"a": 1, "b": 1, "c": 1}, "lower": 4}]}
    response = client.post("/linear-program", json=body)
    assert response.status_code == 200
    assert response.json()["status"] == "infeasible"
    assert response.json()["objective"] is None
    assert response.json()["values"] is None


def test_linear_program_unknown_variable_is_400(client: TestClient) -> None:
    response = client.post("/linear-program", json={**LINEAR_PROGRAM, "maximize": {"z": 1}})
    assert response.status_code == 400


def test_linear_program_with_no_variable_is_400(client: TestClient) -> None:
    response = client.post("/linear-program", json={"variables": [], "maximize": {}, "constraints": []})
    assert response.status_code == 400


def test_nan_in_the_linear_program_is_422(client: TestClient) -> None:
    body = '{"variables": ["a"], "maximize": {"a": NaN}, "constraints": []}'
    response = client.post("/linear-program", content=body, headers={"content-type": "application/json"})
    assert response.status_code == 422
