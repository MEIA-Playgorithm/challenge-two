import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier


def data() -> tuple[list, list, list]:
    random = np.random.default_rng(42)
    x = random.normal(size=(120, 3))
    y = (x[:, 0] + x[:, 1] > 0).astype(int)
    x[::5, 1] = np.nan
    x[:, 2] = np.nan
    inputs = [[None if np.isnan(v) else float(v) for v in row] for row in x]
    return inputs, y[:, None].tolist(), [[None, -1.0, None], [0.25, None, None], [100.0, 100.0, None]]


@pytest.mark.parametrize(
    ("algorithm", "parameters"),
    [("logistic_regression", {"C": c}) for c in [0.1, 1.0, 10.0]]
    + [("elastic_net", {"C": c}) for c in [0.03, 0.1]]
    + [("decision_tree", {"max_depth": depth}) for depth in [3, 4]]
    + [("random_forest", {})]
    + [("gradient_boosting", {"l2_regularization": l2}) for l2 in [1.0, 10.0]]
    + [("gradient_boosting", {"l2_regularization": 1.0, "max_depth": 5})],
)
def test_numeric_json_matches_reference_pipeline(client: TestClient, algorithm: str, parameters: dict) -> None:
    inputs, outputs, queries = data()
    imputer = SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)
    if algorithm == "logistic_regression":
        pipeline = make_pipeline(
            imputer, StandardScaler(), LogisticRegression(C=parameters["C"], max_iter=2000, random_state=42)
        )
    elif algorithm == "elastic_net":
        pipeline = make_pipeline(
            imputer,
            StandardScaler(),
            LogisticRegression(C=parameters["C"], l1_ratio=0.5, solver="saga", max_iter=5000, random_state=42),
        )
    elif algorithm == "decision_tree":
        pipeline = make_pipeline(
            imputer, DecisionTreeClassifier(max_depth=parameters["max_depth"], min_samples_leaf=50, random_state=42)
        )
    elif algorithm == "random_forest":
        pipeline = make_pipeline(
            imputer,
            RandomForestClassifier(
                n_estimators=300, max_depth=10, min_samples_leaf=15, max_features="sqrt", random_state=42, n_jobs=2
            ),
        )
    else:
        pipeline = make_pipeline(
            imputer,
            HistGradientBoostingClassifier(
                max_iter=200,
                learning_rate=0.05,
                max_depth=parameters.get("max_depth", 3),
                l2_regularization=parameters["l2_regularization"],
                early_stopping=False,
                random_state=42,
            ),
        )
    pipeline.fit(np.array(inputs, dtype=float), np.array(outputs).ravel())
    response = client.post(
        "/train",
        json={
            "algorithm": algorithm,
            "features": ["x", "y", "empty"],
            "targets": ["label"],
            "inputs": inputs,
            "outputs": outputs,
            "parameters": parameters,
        },
    )
    assert response.status_code == 200, response.text
    model = json.loads(json.dumps(response.json()))
    predicted = client.post("/predict", json={"model": model, "inputs": queries})
    assert predicted.status_code == 200, predicted.text
    np.testing.assert_allclose(
        np.array(predicted.json()["predictions"])[:, 0],
        pipeline.predict_proba(np.array(queries, dtype=float))[:, 1],
        atol=1e-12,
    )
    assert model["fills"] == pytest.approx(pipeline.steps[0][1].statistics_.tolist())


def test_elastic_net_sets_a_useless_input_to_0(client: TestClient) -> None:
    random = np.random.default_rng(7)
    inputs = random.normal(size=(400, 2))
    outputs = (inputs[:, 0] + random.normal(size=400) > 0).astype(int)
    body = {
        "features": ["signal", "noise"],
        "targets": ["label"],
        "inputs": inputs.tolist(),
        "outputs": outputs[:, None].tolist(),
        "parameters": {"C": 0.03},
        "algorithm": "elastic_net",
    }
    signal, noise = client.post("/train", json=body).json()["coefficients"]
    assert signal > 0
    assert noise == 0


def test_multioutput_regression_matches_reference(client: TestClient) -> None:
    inputs, _, queries = data()
    outputs = [[float(i), float(i * 2)] for i in range(len(inputs))]
    response = client.post(
        "/train",
        json={
            "algorithm": "random_forest",
            "task": "regression",
            "features": ["x", "y", "empty"],
            "targets": ["one", "two"],
            "inputs": inputs,
            "outputs": outputs,
        },
    )
    assert response.status_code == 200, response.text
    reference = make_pipeline(
        SimpleImputer(keep_empty_features=True),
        RandomForestRegressor(
            n_estimators=80, max_depth=12, min_samples_leaf=30, max_features=0.8, random_state=42, n_jobs=2
        ),
    ).fit(np.array(inputs, dtype=float), outputs)
    predicted = client.post("/predict", json={"model": response.json(), "inputs": queries})
    np.testing.assert_allclose(
        predicted.json()["predictions"], reference.predict(np.array(queries, dtype=float)), atol=1e-12
    )


@pytest.mark.parametrize(
    "changes",
    [{"outputs": [[1]] * 120}, {"parameters": {"C": 5}}, {"parameters": {"unknown": 1}}, {"task": "regression"}],
)
def test_invalid_training_is_rejected(client: TestClient, changes: dict) -> None:
    inputs, outputs, _ = data()
    body = {
        "algorithm": "logistic_regression",
        "features": ["x", "y", "empty"],
        "targets": ["label"],
        "inputs": inputs,
        "outputs": outputs,
    }
    assert client.post("/train", json={**body, **changes}).status_code == 400


def test_cyclic_tree_is_rejected(client: TestClient) -> None:
    inputs, outputs, queries = data()
    model = client.post(
        "/train",
        json={
            "algorithm": "random_forest",
            "features": ["x", "y", "empty"],
            "targets": ["label"],
            "inputs": inputs,
            "outputs": outputs,
        },
    ).json()
    model["trees"][0][0]["left"] = 0
    assert client.post("/predict", json={"model": model, "inputs": queries}).status_code == 400
