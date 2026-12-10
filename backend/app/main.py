"""BriefReady API application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, core, projects, review, workspace_extras
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.middleware import RequestContextMiddleware, UnhandledErrorMiddleware
from app.db.session import create_all, dispose_engine
from app.engines.lexicon import get_lexicon

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("briefready")
logging.getLogger("fontTools").setLevel(logging.WARNING)

DESCRIPTION = """
Evidence-verified project briefs from client conversations.

* **Core (anonymous, stateless):** `/health`, `/api/v1/samples`, `/api/v1/analyze`, `/api/v1/briefs/generate`, `/api/v1/exports/*`.
* **Workspace (bearer token):** accounts, projects, review, versions, collaboration, sharing, exports and webhooks.

Rules-first: every response states its real `analysis_mode` (`rules_only`, `llm_enhanced` or `rules_fallback`).
Errors always use `{"error": {"code", "message", "details", "request_id"}}`.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    s.resolved_jwt_secret()  # fail fast in production without JWT_SECRET
    if not s.jwt_secret:
        log.warning("JWT_SECRET is not set; using an ephemeral development secret (tokens reset on restart).")
    get_lexicon()  # validate lexicons at startup
    if s.db_auto_create:
        await create_all()
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version=s.api_version, description=DESCRIPTION, lifespan=lifespan,
                  docs_url="/docs", redoc_url="/redoc", openapi_url="/openapi.json")
    # Order: last added is outermost. CORS wraps everything so 413/500 responses stay readable by the browser.
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(RequestContextMiddleware, max_body=s.max_request_bytes)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origin_list, allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type", "X-Request-ID"], expose_headers=["X-Request-ID", "Content-Disposition"])
    install_error_handlers(app)
    for r in (core.router, auth.router, projects.router, review.router, workspace_extras.versions, workspace_extras.members,
              workspace_extras.shares, workspace_extras.shared, workspace_extras.hooks):
        app.include_router(r)
    return app


app = create_app()
