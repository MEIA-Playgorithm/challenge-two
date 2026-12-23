import pytest
from fastapi.testclient import TestClient


def train_body(**changes: object) -> dict:
    """Exact data: y = 1 + 2 * x1 - 3 * x2."""
    inputs = [[1.0, 2.0], [2.0, 1.0], [3.0, 5.0], [4.0, 3.0]]
    body = {
        "algorithm": "linear_regression",
        "features": ["x1", "x2"],
        "targets": ["y"],
        "inputs": inputs,
        "outputs": [[1 + 2 * x1 - 3 * x2] for x1, x2 in inputs],
    }
    return {**body, **changes}


def test_coefficients_of_exact_data_are_recovered(client: TestClient) -> None:
    model = client.post("/train", json=train_body()).json()

    assert model["algorithm"] == "linear_regression"
    assert model["feature_means"] == [2.5, 2.75]
    assert model["intercepts"] == pytest.approx([1.0])
    assert model["coefficients"][0] == pytest.approx([2.0, -3.0])


def test_contract_example(client: TestClient) -> None:
    body = {
        "algorithm": "ridge",
        "features": ["x1", "x2"],
        "targets": ["points"],
        "inputs": [[1.0, 2.0], [2.0, None], [3.0, 1.0]],
        "outputs": [[5.0], [7.0], [10.0]],
    }

    model = client.post("/train", json=body).json()
    predicted = client.post("/predict", json={"model": model, "inputs": [[1.0, 2.0], [None, 3.0]]})

    assert model["feature_means"] == [2.0, 1.5]
    assert len(predicted.json()["predictions"]) == 2


def test_missing_input_counts_as_the_mean(client: TestClient) -> None:
    model = client.post("/train", json=train_body()).json()

    predicted = client.post("/predict", json={"model": model, "inputs": [[None, 1.0]]}).json()

    assert predicted["predictions"][0] == pytest.approx([1 + 2 * 2.5 - 3])


def test_feature_with_no_value_gets_mean_0(client: TestClient) -> None:
    inputs = [[1.0, None], [2.0, None], [3.0, None]]

    model = client.post("/train", json=train_body(inputs=inputs, outputs=[[2.0], [4.0], [6.0]])).json()

    assert model["feature_means"] == [2.0, 0.0]
    assert model["coefficients"][0] == pytest.approx([2.0, 0.0])


def test_same_request_same_answer(client: TestClient) -> None:
    body = train_body(algorithm="ridge")

    assert client.post("/train", json=body).json() == client.post("/train", json=body).json()


@pytest.mark.parametrize(
    "changes",
    [
        {"inputs": [], "outputs": []},
        {"inputs": [[1.0]] * 4},
        {"outputs": [[1.0]]},
    ],
)
def test_bad_request_is_400(client: TestClient, changes: dict) -> None:
    assert client.post("/train", json=train_body(**changes)).status_code == 400


def test_unknown_algorithm_and_nan_are_422(client: TestClient) -> None:
    assert client.post("/train", json=train_body(algorithm="lasso")).status_code == 422

    text = '{"algorithm": "ridge", "features": ["x"], "targets": ["y"], "inputs": [[NaN]], "outputs": [[1]]}'
    response = client.post("/train", content=text, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
