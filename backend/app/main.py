import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import text

from app.api.v1 import api_router
from app.core.config import settings
from app.core.errors import install_error_handlers
from app.core.logging import RequestContextMiddleware, configure_logging, metrics
from app.db.session import SessionLocal
from app.services.ai_client import AIServiceError, get_ai_client

configure_logging(settings.log_level)
log = logging.getLogger("smartroad")

DESCRIPTION = """
SmartRoad AI — road damage reporting, AI detection, review and maintenance tracking.

* **Authorize** with the `/auth/token` endpoint (email as username).
* AI results carry `detection_mode`: `model` (real inference), `demo` (no trained model configured,
  no detections produced), or `unavailable` (AI service failure).
* Severity is an inspection-priority estimate, not a physical measurement.
"""


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="1.0.0", description=DESCRIPTION,
                  openapi_url=f"{settings.api_prefix}/openapi.json", docs_url="/docs", redoc_url="/redoc")
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["x-request-id"])
    install_error_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.get("/health/live", tags=["health"])
    def live():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    def ready():
        checks = {}
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception as exc:  # noqa: BLE001
            checks["database"] = f"error: {exc.__class__.__name__}"
        try:
            info = get_ai_client().model_info()
            checks["ai_service"] = f"ok ({info.get('mode')})"
        except AIServiceError:
            checks["ai_service"] = "unreachable"  # degraded, not fatal: reports still accepted
        ok = checks["database"] == "ok"
        return JSONResponse({"status": "ok" if ok else "error", "checks": checks}, status_code=200 if ok else 503)

    @app.get("/metrics", include_in_schema=False, response_class=PlainTextResponse)
    def prometheus_metrics():
        return metrics.render()

    return app


app = create_app()
