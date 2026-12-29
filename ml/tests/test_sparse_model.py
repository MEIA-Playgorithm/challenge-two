import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

from main import create_app


@pytest.mark.parametrize("alpha", [10, 100, 1000])
def test_sparse_http_matches_native_ridge_and_ignores_unknown_categories(alpha: int) -> None:
    rows = [{"a": 1.0, "b": -1.0}, {"a": -1.0, "c": 1.0}, {"b": 1.0, "c": -1.0}]
    y = [12.0, -4.0, 3.0]
    query = [*rows, {"never_seen": 1.0}]
    vectorizer = DictVectorizer()
    reference = Ridge(alpha=alpha, solver="lsqr").fit(vectorizer.fit_transform(rows), y)
    client = TestClient(create_app())
    trained = client.post("/train/sparse-ridge", json={"inputs": rows, "outputs": y, "alpha": alpha})
    assert trained.status_code == 200
    model = trained.json()
    assert "never_seen" not in model["features"]
    response = client.post("/predict/sparse", json={"model": model, "inputs": query})
    assert response.status_code == 200
    np.testing.assert_allclose(
        np.array(response.json()["predictions"])[:, 0], reference.predict(vectorizer.transform(query))
    )


def test_sparse_rejects_bad_grid_and_nonfinite_data() -> None:
    client = TestClient(create_app())
    assert (
        client.post("/train/sparse-ridge", json={"inputs": [{"a": 1}], "outputs": [1], "alpha": 1}).status_code == 400
    )
    assert (
        client.post("/train/sparse-ridge", json={"inputs": [{"a": "nan"}], "outputs": [1], "alpha": 10}).status_code
        == 422
    )


def test_ridge_alpha_100_remains_a_numeric_linear_model() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/train",
        json={
            "algorithm": "ridge",
            "parameters": {"alpha": 100},
            "task": "regression",
            "features": ["x"],
            "targets": ["y"],
            "inputs": [[0], [1], [2]],
            "outputs": [[0], [2], [4]],
        },
    )
    assert response.status_code == 200
    assert response.json()["algorithm"] == "ridge"
    assert response.json()["coefficients"][0][0] < 0.1
