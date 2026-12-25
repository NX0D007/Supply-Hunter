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


def test_optimize_endpoint_matches_curated_phrase_without_changing_terms() -> None:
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
        "detected_category": "Packaging",
        "suggestions": [],
        "warnings": [],
    }


def test_optimize_endpoint_returns_curated_synonym_for_phrase_match() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": "Recyclable paperboard packaging", "language": "en"},
    )

    assert response.status_code == 200
    assert response.json()["normalized_product"] == "Recyclable paperboard packaging"
    assert response.json()["extracted_terms"] == [
        "Recyclable",
        "paperboard",
        "packaging",
    ]
    assert response.json()["detected_category"] == "Packaging"
    assert response.json()["suggestions"] == [
        {"term": "cardboard", "language": "en", "source": "curated_synonym"}
    ]


def test_optimize_endpoint_adds_curated_knowledge_base_synonyms() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": "paperboard", "language": "en"},
    )

    assert response.status_code == 200
    assert response.json()["normalized_product"] == "paperboard"
    assert response.json()["extracted_terms"] == ["paperboard"]
    assert response.json()["detected_category"] == "Packaging"
    assert response.json()["suggestions"] == [
        {"term": "cardboard", "language": "en", "source": "curated_synonym"}
    ]


def test_optimize_endpoint_preserves_arabic_product_and_suggestion() -> None:
    product_name = "لوحة الدوائر المطبوعة"
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": product_name, "language": "ar"},
    )

    assert response.status_code == 200
    assert response.json()["normalized_product"] == product_name
    assert response.json()["extracted_terms"] == ["لوحة", "الدوائر", "المطبوعة"]
    assert response.json()["detected_category"] == "Electronics"
    assert response.json()["suggestions"] == [
        {"term": "دائرة مطبوعة", "language": "ar", "source": "curated_synonym"}
    ]


def test_optimize_endpoint_reports_unsupported_suggestion_language() -> None:
    response = client.post(
        "/api/v1/optimize",
        json={"product_name": "paperboard", "language": "de"},
    )

    assert response.status_code == 200
    assert response.json()["detected_category"] == "Packaging"
    assert response.json()["suggestions"] == []
    assert response.json()["warnings"]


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
