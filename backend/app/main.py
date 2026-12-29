import hmac
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import AppConfig
from app.context import AppContext, build_context
from app.routers import auth, gpu, images, logs, models, sessions, settings, usage


def create_app(config: AppConfig | None = None, custom_ctx: AppContext | None = None) -> FastAPI:
    cfg = config or AppConfig()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if custom_ctx is None:
            app.state.ctx = build_context(cfg)
        else:
            app.state.ctx = custom_ctx
        app.state.ctx.models.start_watcher()
        yield
        app.state.ctx.models.stop_watcher()
        app.state.ctx.auth_flow.cancel_flow()
        app.state.ctx.runner.registry.cancel_all()

    app = FastAPI(title="AeroLAB Local API", version="1.0.2", lifespan=lifespan)

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver"],
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[],
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Colab-Session"],
    )

    if cfg.api_token:
        expected_token = cfg.api_token

        @app.middleware("http")
        async def require_local_auth(request: Request, call_next):
            path = request.url.path
            if path.startswith("/api/v1/") and path != "/api/v1/health" and request.method != "OPTIONS":
                auth_header = request.headers.get("authorization", "")
                bearer = auth_header[7:].strip() if auth_header.startswith("Bearer ") else ""
                cookie_tok = request.cookies.get("aerolab_token", "")
                candidate = bearer or cookie_tok
                if not candidate or not hmac.compare_digest(candidate, expected_token):
                    return JSONResponse(status_code=401, content={"detail": "Local API token missing or invalid."})
                if not bearer and cookie_tok and request.method not in ("GET", "HEAD"):
                    sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
                    if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
                        return JSONResponse(
                            status_code=403,
                            content={"detail": "Cross-site cookie mutation blocked."},
                        )
                    origin = request.headers.get("origin", "").strip().rstrip("/")
                    host = request.headers.get("host", "").strip()
                    if origin and host and origin not in (f"http://{host}", f"https://{host}"):
                        return JSONResponse(
                            status_code=403,
                            content={"detail": "Cross-origin cookie mutation blocked."},
                        )
            response = await call_next(request)
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "no-referrer")
            return response

    @app.get("/api/v1/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "app": "AeroLAB", "demo_mode": cfg.demo_mode}

    app.include_router(auth.router)
    app.include_router(usage.router)
    app.include_router(sessions.router)
    app.include_router(models.router)
    app.include_router(images.router)
    app.include_router(settings.router)
    app.include_router(gpu.router)
    app.include_router(logs.router)

    dist_dir = cfg.frontend_dist_dir
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str) -> FileResponse:
            if full_path.startswith(("api/", "v1/")):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_relative_to(dist_dir.resolve()) and candidate.is_file():
                return FileResponse(candidate)
            resp = FileResponse(dist_dir / "index.html")
            if cfg.api_token:
                resp.set_cookie(
                    key="aerolab_token",
                    value=cfg.api_token,
                    httponly=True,
                    samesite="strict",
                    path="/api/v1",
                )
            return resp

    return app


if __name__ == "app.main":
    app = None  # Avoid double instantiation when launcher imports create_app

