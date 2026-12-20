from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "model_loaded": False,
    }


def test_optimize_endpoint_returns_literal_terms() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": "Recyclable cardboard packaging", "language": "en"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "normalized_product": "Recyclable cardboard packaging",
        "extracted_terms": ["Recyclable", "cardboard", "packaging"],
        "language": "en",
        "method": "deterministic_baseline",
    }


def test_optimize_endpoint_rejects_empty_product_name() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": " \t\n "},
    )

    assert response.status_code == 422
    assert "product_name" in response.text


def test_optimize_endpoint_rejects_invalid_data() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": ["cardboard"], "language": 7},
    )

    assert response.status_code == 422
