import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

# 3 groups far from each other. The second feature is 100 times bigger, so it needs the scaling.
CENTRES = np.array([[0.0, 0.0, 0.0], [5.0, 500.0, 0.0], [0.0, 500.0, 5.0]])
ROWS = np.vstack([centre + np.random.default_rng(1).normal(size=(20, 3)) * [1, 100, 1] / 4 for centre in CENTRES])


def fit(client: TestClient, **changes: object) -> dict:
    body = {"features": ["a", "b", "c"], "inputs": ROWS.tolist(), "clusters": 3, **changes}
    response = client.post("/clusters/train", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_it_finds_the_groups_and_gives_the_same_answer_as_scikit_learn(client: TestClient) -> None:
    model = fit(client)
    answer = client.post("/clusters/predict", json={"model": model, "inputs": ROWS.tolist()}).json()

    assert sorted(model["sizes"]) == [20, 20, 20]
    assert model["silhouette"] > 0.6
    scaled = StandardScaler().fit_transform(ROWS)
    assert answer["clusters"] == KMeans(3, n_init=10, random_state=42).fit(scaled).labels_.tolist()
    pca = PCA(2).fit(scaled)
    np.testing.assert_allclose(answer["places"], pca.transform(scaled), atol=1e-9)
    np.testing.assert_allclose(model["explained"], pca.explained_variance_ratio_)


def test_a_new_row_goes_to_the_nearest_centre(client: TestClient) -> None:
    model = fit(client)
    rows = [ROWS[0].tolist(), CENTRES[0].tolist(), CENTRES[1].tolist()]

    clusters = client.post("/clusters/predict", json={"model": model, "inputs": rows}).json()["clusters"]

    assert clusters[0] == clusters[1] != clusters[2]


def test_a_second_fit_gives_the_same_model(client: TestClient) -> None:
    assert fit(client) == fit(client)


@pytest.mark.parametrize(
    "changes",
    [
        {"inputs": []},
        {"inputs": [[1.0, 2.0]]},
        {"clusters": 1},
        {"clusters": 60},
        {"inputs": [[1.0, 2.0, 3.0]] * 10},
        {"features": ["a"], "inputs": [[1.0], [2.0], [3.0], [4.0]]},
    ],
)
def test_a_request_that_makes_no_sense_gets_status_400(client: TestClient, changes: dict) -> None:
    body = {"features": ["a", "b", "c"], "inputs": ROWS.tolist(), "clusters": 3, **changes}

    assert client.post("/clusters/train", json=body).status_code == 400


def test_a_model_with_the_wrong_sizes_gets_status_400(client: TestClient) -> None:
    model = fit(client)

    for bad in ({**model, "means": [0.0]}, {**model, "scales": [1.0, 0.0, 1.0]}, {**model, "centres": [[0.0]]}):
        response = client.post("/clusters/predict", json={"model": bad, "inputs": ROWS.tolist()})
        assert response.status_code == 400


def test_a_missing_value_gets_status_422(client: TestClient) -> None:
    body = {"features": ["a", "b", "c"], "inputs": [[1.0, None, 2.0]], "clusters": 2}

    assert client.post("/clusters/train", json=body).status_code == 422
