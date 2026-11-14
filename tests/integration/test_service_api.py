"""Integration tests for the FastAPI service (API + admin pages).

Uses FastAPI's TestClient with writable stores redirected to a temp dir via
the ``settings`` fixture, so seed data is never mutated.
"""

import pytest
from fastapi.testclient import TestClient

from service.main import create_app

CYRILLIC_A = "а"
SPOOF_PAYPAL = f"p{CYRILLIC_A}yp{CYRILLIC_A}l.com"


@pytest.fixture()
def client(settings):
    app = create_app(settings)
    with TestClient(app, base_url="http://127.0.0.1:8000",
                    headers={"X-Local-Token": app.state.local_api_token}) as test_client:
        yield test_client


def test_health(client) -> None:
    payload = client.get("/api/v1/health").json()
    assert payload["status"] == "ok"
    assert payload["unicode_version"] == "16.0.0"
    assert payload["watchlist_size"] > 100
    assert payload["llm_configured"] is False
    assert payload["llm_model"] == "deepseek-v4.1-flash"


def test_llm_review_requires_configuration(client) -> None:
    response = client.post("/api/v1/llm-review", json={"text": "aattacker.com"})
    assert response.status_code == 503
    assert "UD_LLM_API_KEY" in response.json()["detail"]


def test_llm_review_success_with_mocked_client(settings, monkeypatch) -> None:
    from unicode_detector.review import service as review_module

    monkeypatch.setattr(
        review_module.OpenCodeGoClient,
        "complete_chat",
        lambda self, messages: '{"dangerous": true, "explanation": "Imitates a trusted bank."}',
    )
    configured = settings.model_copy(update={"llm_api_key": "test-key"})
    with TestClient(create_app(configured), base_url="http://127.0.0.1:8000") as llm_client:
        response = llm_client.post(
            "/api/v1/llm-review",
            json={
                "text": SPOOF_PAYPAL,
                "page_url": "http://127.0.0.1:8080/spoofed.html",
                "page_title": "Attack catalog",
                "page_kind": "link-target",
            },
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["dangerous"] is True
    assert payload["explanation"]
    assert payload["model"] == "deepseek-v4.1-flash"


def test_analyze_spoof_and_benign(client) -> None:
    response = client.post(
        "/api/v1/analyze", json={"texts": [SPOOF_PAYPAL, "paypal.com"]}
    )
    assert response.status_code == 200
    results = response.json()["results"]
    assert results[0]["risk"] == "high"
    assert results[0]["matched_trusted_name"] == "paypal.com"
    assert any(f["positions"] for f in results[0]["findings"])
    # Presentation contract: variant rows are exposed to the frontends.
    variant_positions = [row["position"] for row in results[0]["variants"]]
    assert variant_positions == [1, 4]
    assert "U+0061" in results[0]["variants"][0]["imitates"]
    assert results[1]["risk"] == "low"


def test_watchlist_crud(client) -> None:
    assert client.post(
        "/api/v1/watchlist", json={"name": "testbrand.example", "source": "test"}
    ).status_code == 201
    # Duplicate is rejected.
    assert client.post(
        "/api/v1/watchlist", json={"name": "testbrand.example"}
    ).status_code == 409
    # The new entry immediately affects detection.
    spoof = f"testbr{CYRILLIC_A}nd.example"
    result = client.post("/api/v1/analyze", json={"texts": [spoof]}).json()
    assert result["results"][0]["matched_trusted_name"] == "testbrand.example"
    assert client.delete("/api/v1/watchlist/testbrand.example").status_code == 200
    assert client.delete("/api/v1/watchlist/testbrand.example").status_code == 404


def test_watchlist_bulk_import(client) -> None:
    response = client.post(
        "/api/v1/watchlist/bulk",
        json={"lines": "bulkone.example\nbulktwo.example,demo\n\n"},
    ).json()
    assert response["added"] == 2
    assert response["skipped"] == 0


def test_rules_crud_and_test_endpoint(client) -> None:
    created = client.post(
        "/api/v1/rules", json={"pattern": r"verify[-_]?account", "description": "phish"}
    )
    assert created.status_code == 201
    rule_id = created.json()["id"]

    toggle = client.patch(f"/api/v1/rules/{rule_id}", json={"enabled": False})
    assert toggle.status_code == 200
    assert toggle.json()["enabled"] is False

    invalid = client.post("/api/v1/rules", json={"pattern": "(broken"})
    assert invalid.status_code == 422

    probe = client.post(
        "/api/v1/rules/test", json={"pattern": r"\d+", "text": "order 42 today"}
    ).json()
    assert probe["valid"] is True
    assert probe["matches"] == ["42"]

    assert client.delete(f"/api/v1/rules/{rule_id}").status_code == 200


def test_admin_pages_render(client) -> None:
    for path in ("/admin", "/admin/watchlist", "/admin/rules", "/admin/architecture"):
        response = client.get(path)
        assert response.status_code == 200
        assert "Homoglyph Detector" in response.text
    # The architecture page carries the diagram and the pipeline story.
    arch = client.get("/admin/architecture")
    assert "<svg" in arch.text
    assert "Detection pipeline" in arch.text
