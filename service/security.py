"""Browser origin checks and per-process tokens for local admin writes."""

from __future__ import annotations

import re
import secrets

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

EXTENSION_ORIGIN = r"chrome-extension://[a-p]{32}"
TOKEN_HEADER = "X-Local-Token"


def configure_local_security(app: FastAPI, port: int) -> None:
    """Limit browser callers and require a token before modifying stores.

    The admin receives the token in same-origin HTML. The extension never
    needs it because it only analyzes strings and requests manual review.
    This protects against web pages, not another local process/user.
    """
    origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
    app.state.local_api_token = secrets.token_urlsafe(32)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(origins),
        allow_origin_regex=EXTENSION_ORIGIN,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", TOKEN_HEADER],
    )

    @app.middleware("http")
    async def guard_browser_requests(request: Request, call_next):
        origin = request.headers.get("origin")
        trusted_origin = origin in origins or bool(
            origin and re.fullmatch(EXTENSION_ORIGIN, origin)
        )
        if request.url.path.startswith("/api/v1/"):
            if origin is not None and not trusted_origin:
                return JSONResponse({"detail": "Browser origin is not allowed"}, status_code=403)
            store_write = (
                request.method in {"POST", "PATCH", "DELETE"}
                and request.url.path.startswith(("/api/v1/watchlist", "/api/v1/rules"))
            )
            if store_write and not secrets.compare_digest(
                request.headers.get(TOKEN_HEADER, "").encode("utf-8"),
                app.state.local_api_token.encode("ascii"),
            ):
                return JSONResponse({"detail": "Local admin token required"}, status_code=403)
        response = await call_next(request)
        if request.url.path.startswith("/admin"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        return response

    # Reject rebinding-style Host headers before serving the admin token.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
