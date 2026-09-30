"""FastAPI application factory and local launcher.

Binds to 127.0.0.1 only: the service is a local backend for the browser
extension and admin pages, and must never be exposed to a network (see
docs/DEPLOYMENT.md).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from service.api import analyze, review, rules, watchlist
from unicode_detector.core.config import Settings
from unicode_detector.pipeline.factory import create_default_pipeline
from unicode_detector.review.service import ReviewService

logger = logging.getLogger(__name__)

ADMIN_DIR = Path(__file__).resolve().parent / "admin"

# The host stays hardcoded: the service must remain localhost-only.
HOST = "127.0.0.1"
# PORT is overridable so scripts/run_service.sh and uvicorn never disagree
# about which port is being cleaned up and bound.
PORT = int(os.environ.get("PORT", "8000"))


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app with the detection pipeline fully loaded."""
    app = FastAPI(
        title="Unicode Homoglyph Detector",
        version="0.1.0",
        description="Local detection service for the COMP 4334 course project.",
    )
    app.state.pipeline = create_default_pipeline(settings)
    app.state.review_service = ReviewService(app.state.pipeline.settings, app.state.pipeline)

    # Permissive CORS is acceptable here because the service is localhost-only;
    # the extension's service worker calls the API from arbitrary page origins.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(analyze.router, prefix="/api/v1")
    app.include_router(watchlist.router, prefix="/api/v1")
    app.include_router(rules.router, prefix="/api/v1")
    app.include_router(review.router, prefix="/api/v1")

    app.mount(
        "/admin/static",
        StaticFiles(directory=ADMIN_DIR / "static"),
        name="admin-static",
    )
    templates = Jinja2Templates(directory=ADMIN_DIR / "templates")

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/admin")

    @app.get("/admin", include_in_schema=False)
    def admin_dashboard(request: Request):
        pipeline = request.app.state.pipeline
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "active_page": "dashboard",
                "unicode_version": pipeline.settings.unicode_version(),
                "stage_names": pipeline.stage_names,
                "watchlist_size": len(pipeline.watchlist.entries()),
                "rule_count": len(pipeline.rule_store.rules()),
                "llm_configured": pipeline.settings.llm_configured,
                "llm_model": pipeline.settings.llm_model,
            },
        )

    @app.get("/admin/watchlist", include_in_schema=False)
    def admin_watchlist(request: Request):
        entries = request.app.state.pipeline.watchlist.entries()
        return templates.TemplateResponse(
            request,
            "watchlist.html",
            {"active_page": "watchlist", "entries": entries},
        )

    @app.get("/admin/architecture", include_in_schema=False)
    def admin_architecture(request: Request):
        pipeline = request.app.state.pipeline
        return templates.TemplateResponse(
            request,
            "architecture.html",
            {
                "active_page": "architecture",
                "unicode_version": pipeline.settings.unicode_version(),
            },
        )

    @app.get("/admin/rules", include_in_schema=False)
    def admin_rules(request: Request):
        rule_list = request.app.state.pipeline.rule_store.rules()
        return templates.TemplateResponse(
            request,
            "rules.html",
            {"active_page": "rules", "rules": rule_list},
        )

    return app


app = create_app()


def main() -> None:
    """Launch the service with uvicorn on localhost."""
    import uvicorn

    logging.basicConfig(level=logging.INFO)
    logger.info("Starting detection service on http://%s:%d", HOST, PORT)
    uvicorn.run("service.main:app", host=HOST, port=PORT, reload=False)


if __name__ == "__main__":
    main()
