from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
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

    app = FastAPI(title="AeroLAB Local API", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["null"],
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Colab-Session"],
    )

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
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
