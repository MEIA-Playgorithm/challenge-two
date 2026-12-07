from pathlib import Path

from fastapi.testclient import TestClient

from conftest import SPLIT, train_body


def test_train_and_predict_classifier(client: TestClient, tmp_path: Path) -> None:
    trained = client.post("/train", json=train_body())
    predicted = client.post(
        "/models/win_model/predict", json={"rows": [{"x1": 2.0, "x2": 0.0}, {"x1": -2.0, "x2": None}]}
    )

    assert trained.status_code == 200, trained.text
    summary = trained.json()
    assert summary["task"] == "classification"
    assert summary["split"] == SPLIT
    assert summary["rows"] == {"train": 180, "validation": 60, "test": 60}
    assert set(summary["validation"]) == {"log_loss", "accuracy", "brier_score", "roc_auc"}
    assert (tmp_path / "win_model" / "model.joblib").exists()
    assert client.get("/models").json() == [summary]
    high, low = predicted.json()["predictions"]
    assert high[0] > 0.8
    assert low[0] < 0.2


def test_train_regressor_scores_each_target(client: TestClient) -> None:
    body = train_body("player", target=["points", "assists"], technique="ridge")

    summary = client.post("/train", json=body).json()
    predicted = client.post("/models/player/predict", json={"rows": [{"x1": 1.0, "x2": 1.0}]})

    assert summary["task"] == "regression"
    assert set(summary["test"]) == {"mean_mae"} | {f"{m}_{t}" for m in ["mae", "rmse", "r2"] for t in body["target"]}
    points, assists = predicted.json()["predictions"][0]
    assert abs(points - 4.0) < 0.2
    assert abs(assists) < 0.2


def test_logistic_regression_needs_a_0_1_target(client: TestClient) -> None:
    assert client.post("/train", json=train_body(target=["points"])).status_code == 400


def test_unknown_names_give_status_404(client: TestClient) -> None:
    assert client.get("/models/missing").status_code == 404
    assert client.post("/models/missing/predict", json={"rows": []}).status_code == 404


def test_a_bad_name_gives_status_422(client: TestClient) -> None:
    assert client.post("/train", json=train_body("../escape")).status_code == 422
    assert client.get("/models/Bad-Name").status_code == 422
