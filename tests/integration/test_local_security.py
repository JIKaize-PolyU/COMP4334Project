"""Exercise hostile browser origins, admin tokens and extension access."""

from fastapi.testclient import TestClient

from service.main import create_app


def test_cross_origin_cannot_read_or_modify_stores(settings) -> None:
    app = create_app(settings)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        headers = {"Origin": "https://hostile.example"}
        preflight = client.options("/api/v1/watchlist", headers={
            **headers, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        assert preflight.status_code == 403
        assert "access-control-allow-origin" not in preflight.headers
        response = client.post("/api/v1/watchlist", headers={
            **headers, "X-Local-Token": app.state.local_api_token,
        }, json={"name": "blocked.example"})
        assert response.status_code == 403
        assert client.get("/api/v1/health", headers=headers).status_code == 403
        assert not any(e.name == "blocked.example" for e in app.state.pipeline.watchlist.entries())


def test_writes_need_token_and_admin_supplies_it(settings) -> None:
    app = create_app(settings)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        payload = {"name": "local-test.example"}
        assert client.post("/api/v1/watchlist", json=payload).status_code == 403
        admin = client.get("/admin")
        assert app.state.local_api_token in admin.text
        assert admin.headers["cache-control"] == "no-store"
        assert admin.headers["x-frame-options"] == "DENY"
        headers = {"X-Local-Token": app.state.local_api_token}
        assert client.post("/api/v1/watchlist", json=payload, headers=headers).status_code == 201
        assert client.delete("/api/v1/watchlist/local-test.example").status_code == 403
        assert client.delete("/api/v1/watchlist/local-test.example", headers=headers).status_code == 200


def test_extension_can_analyze_but_cannot_write_without_token(settings) -> None:
    app = create_app(settings)
    origin = "chrome-extension://" + "a" * 32
    with TestClient(app, base_url="http://127.0.0.1:8000", headers={"Origin": origin}) as client:
        response = client.post("/api/v1/analyze", json={"texts": ["paypal.com"]})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
        assert response.json()["results"][0]["risk"] == "low"
        assert client.post("/api/v1/rules", json={"pattern": "test"}).status_code == 403


def test_rebinding_host_rejected(settings) -> None:
    with TestClient(create_app(settings), base_url="http://rebound.example:8000") as client:
        assert client.get("/admin").status_code == 400
