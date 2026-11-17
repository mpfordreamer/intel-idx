import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from app.config import get_settings
from app.routers import (
    health_router,
    webhook_router,
    monitor_router,
    chat_router,
    idx_router,
    us_router,
    macro_router,
    btc_router,
    crypto_router,
    xau_router,
    waha_router,
    broadcast_router,
    news_router,
)
from app.routers.websocket_router import router as websocket_router
from app.utils.db_session import engine

from app.utils.logger import get_logger, setup_logging
from app.scheduler import scheduler

settings = get_settings()
setup_logging()
logger = get_logger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI Application Lifespan context manager.
    Handles startup initialization and graceful shutdown of async database connection pooling.
    """
    logger.info(
        "Starting IDX-Intel AI Service",
        environment=settings.ENVIRONMENT,
        debug=settings.DEBUG,
    )
    
    # Ensure database schema is up-to-date
    try:
        from app.models import Base
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Base metadata tables checked.")
    except Exception as dbe:
        logger.warning(f"Database schema auto-creation check: {dbe}")

    try:
        from sqlalchemy import text
        async with engine.begin() as conn:
            await conn.execute(text("ALTER TABLE IF EXISTS realtime_market_quotes ADD COLUMN IF NOT EXISTS custom_metrics JSONB DEFAULT '[]'::jsonb;"))
            await conn.execute(text("ALTER TABLE IF EXISTS realtime_market_quotes ALTER COLUMN market_cap TYPE VARCHAR(100);"))
            await conn.execute(text("ALTER TABLE IF EXISTS market_intelligence_snapshots ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();"))
        logger.info("Database schema patches verified (realtime_market_quotes & market_intelligence_snapshots).")
    except Exception as dbe:
        logger.warning(f"Database schema patch check: {dbe}")

    # Seed/sync real-time quotes to PostgreSQL SSOT, then start 1-second WebSocket broadcaster
    async def _init_realtime_data_pipeline():
        try:
            from app.services.realtime_market_sync_service import RealtimeMarketSyncService
            svc = RealtimeMarketSyncService()
            count = await svc.sync_all_quotes()
            logger.info(f"Initial real-time quotes sync to PostgreSQL SSOT completed ({count} records).")
        except Exception as se:
            logger.warning(f"Initial real-time sync failed: {se}")

        # Start 1-second WebSocket real-time market broadcaster loop after DB is hydrated
        from app.services.realtime_stream_service import start_1s_broadcaster_loop
        app.state.broadcaster_task = asyncio.create_task(start_1s_broadcaster_loop())
        logger.info("1-Second WebSocket market broadcaster started.")

        # Initial boot fundamental cache check: if disk cache has 0 files, trigger async background sync
        async def _startup_fundamental_check():
            await asyncio.sleep(5)  # Wait for main event loop & DB connection pool stabilization
            try:
                from pathlib import Path
                root_cache = Path(__file__).resolve().parent.parent / "cache"
                us_cache = list((root_cache / "us" / "fundamental").glob("*.json")) if (root_cache / "us" / "fundamental").exists() else []
                idx_cache = list((root_cache / "idx" / "fundamental").glob("*.json")) if (root_cache / "idx" / "fundamental").exists() else []
                if len(us_cache) == 0 or len(idx_cache) == 0:
                    logger.info("Stock fundamental cache is empty on startup. Triggering initial boot background sync...")
                    from app.services.yahoo_fundamental_service import YahooFundamentalService
                    yfs = YahooFundamentalService()
                    await yfs.sync_all_stock_fundamentals()
                    logger.info("Initial boot stock fundamentals sync completed.")
            except Exception as fe:
                logger.warning(f"Initial boot fundamental sync failed: {fe}")

        asyncio.create_task(_startup_fundamental_check())

    asyncio.create_task(_init_realtime_data_pipeline())

    # Start the dedicated queue worker
    from app.scheduler import _document_queue_worker
    app.state.queue_worker_task = asyncio.create_task(_document_queue_worker())
    
    scheduler.start()
    logger.info("Background scheduler started (cron */5)")
    
    # Startup catch-up background task for Local Device
    async def _startup_catchup_wrapper():
        delay = getattr(settings, "TERNAK_NEWS_STARTUP_DELAY_SECONDS", 15)
        logger.info(f"Local device catch-up worker will check in {delay}s after WAHA socket initializes...")
        await asyncio.sleep(delay)
        try:
            from app.services.sector_service import SectorIntelligenceService
            sec_svc = SectorIntelligenceService()
            res = await sec_svc.check_and_run_daily_ternak_news_catchup()
            logger.info(f"Local device catch-up check completed: {res}")
        except Exception as e:
            logger.error(f"Error during startup catch-up execution: {e}")

    app.state.catchup_task = asyncio.create_task(_startup_catchup_wrapper())

    yield
    
    logger.info("Shutting down IDX-Intel AI Service... Closing database pool")
    try:
        scheduler.shutdown(wait=False)
    except Exception as se:
        logger.warning(f"Error during fast scheduler shutdown: {se}")
    if hasattr(app.state, "queue_worker_task"):
        app.state.queue_worker_task.cancel()
    if hasattr(app.state, "broadcaster_task"):
        app.state.broadcaster_task.cancel()
    if hasattr(app.state, "catchup_task"):
        app.state.catchup_task.cancel()
    logger.info("Background scheduler stopped")
    await engine.dispose()
    logger.info("Database pool closed gracefully")


def create_app() -> FastAPI:
    """
    Factory function for FastAPI application instance.
    """
    application = FastAPI(
        title="IDX-Intel AI Enterprise Corporate Action Intelligence Bot",
        description="Autonomous AI Agent Backend for IDX Corporate Action Intelligence & WhatsApp Alerting",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Base list of allowed local development & production origins
    allowed_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8002",
        "http://127.0.0.1:8002",
        "http://localhost:8045",
        "http://127.0.0.1:8045",
    ]
    if settings.CORS_ORIGINS and settings.CORS_ORIGINS != "*":
        for o in settings.CORS_ORIGINS.split(","):
            if o.strip() and o.strip() not in allowed_origins:
                allowed_origins.append(o.strip())

    # Activity Logging Middleware for IP Detection & Request Latency (Terminal stdout)
    @application.middleware("http")
    async def activity_logging_middleware(request: Request, call_next):
        # Bypass OPTIONS preflight requests completely
        if request.method == "OPTIONS":
            return await call_next(request)

        import time
        from app.utils.activity_logger import log_activity

        start_time = time.perf_counter()
        # Detect real client IP taking into account reverse proxies & Cloudflare
        cf_ip = request.headers.get("cf-connecting-ip")
        x_forwarded = request.headers.get("x-forwarded-for")
        client_ip = (
            cf_ip
            or (x_forwarded.split(",")[0].strip() if x_forwarded else None)
            or (request.client.host if request.client else "127.0.0.1")
        )

        path = request.url.path
        method = request.method

        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            logger.error(
                f"[SERVER_ERROR] Unhandled server exception on {method} {path}: {exc}",
                method=method,
                path=path,
                ip=client_ip,
                duration=f"{duration_ms}ms",
                error=str(exc),
                exc_info=True,
            )
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "detail": "Internal Server Error. Exception captured in structured logs.",
                    "path": path,
                },
            )

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # Ignore static asset files to prevent noise
        if not (path.startswith("/assets") or path.endswith(".ico") or path.endswith(".png") or path.endswith(".webp") or path.endswith(".css") or path.endswith(".js")):
            log_activity(
                label="[IP_DETECTION]",
                summary=f"HTTP {method} {path} -> {response.status_code}",
                details={
                    "ip": client_ip,
                    "method": method,
                    "path": path,
                    "status": response.status_code,
                    "latency": f"{duration_ms}ms",
                },
            )
        return response

    # CORS Middleware as outermost wrapper (handles OPTIONS preflight cleanly)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
    )


    # Register Canonical Routers (Single Responsibility Principle)
    application.include_router(health_router)
    application.include_router(monitor_router)
    application.include_router(webhook_router)
    application.include_router(chat_router)
    application.include_router(idx_router)
    application.include_router(us_router)
    application.include_router(macro_router)
    application.include_router(btc_router)
    application.include_router(crypto_router)
    application.include_router(xau_router)
    application.include_router(waha_router)
    application.include_router(broadcast_router)
    application.include_router(news_router)
    application.include_router(websocket_router)

    # Resolve robust absolute path for frontend directory
    FRONTEND_DIR = Path("/frontend")
    if not FRONTEND_DIR.exists():
        FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

    NO_CACHE_HEADERS = {"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache", "Expires": "0"}

    # UI Pages (include_in_schema=False so they do not pollute OpenAPI /docs)
    @application.get("/", summary="IDX-Intel AI Home (Next.js)", include_in_schema=False)
    async def root_index(request: Request):
        out_index = FRONTEND_DIR / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        legacy_index = FRONTEND_DIR / "index.html"
        if legacy_index.exists():
            return FileResponse(legacy_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(
            status_code=200,
            content={
                "service": "IDX-Intel AI Enterprise Corporate Action Intelligence Bot",
                "version": "2.0.0",
                "edition": "Merah Putih Edition 🇮🇩",
                "docs_url": "http://localhost:8045/docs",
                "health_url": "http://localhost:8045/health",
            },
        )

    @application.get("/chat", include_in_schema=False)
    async def serve_chat():
        for p in [FRONTEND_DIR / "out" / "chat.html", FRONTEND_DIR / "out" / "chat" / "index.html"]:
            if p.exists():
                return FileResponse(p, headers=NO_CACHE_HEADERS)
        out_index = FRONTEND_DIR / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Chat page building or not found"})

    @application.get("/demo", include_in_schema=False)
    async def serve_demo():
        for p in [FRONTEND_DIR / "out" / "demo.html", FRONTEND_DIR / "out" / "demo" / "index.html"]:
            if p.exists():
                return FileResponse(p, headers=NO_CACHE_HEADERS)
        out_index = FRONTEND_DIR / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Demo page building or not found"})

    @application.get("/stocks", include_in_schema=False)
    async def serve_stocks():
        for p in [FRONTEND_DIR / "out" / "stocks.html", FRONTEND_DIR / "out" / "stocks" / "index.html"]:
            if p.exists():
                return FileResponse(p, headers=NO_CACHE_HEADERS)
        for p in [FRONTEND_DIR / "out" / "market-system.html", FRONTEND_DIR / "out" / "market-system" / "index.html"]:
            if p.exists():
                return FileResponse(p, headers=NO_CACHE_HEADERS)
        out_index = FRONTEND_DIR / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Stocks page building or not found"})

    @application.get("/connect", include_in_schema=False)
    async def serve_connect():
        for p in [FRONTEND_DIR / "out" / "connect.html", FRONTEND_DIR / "out" / "connect" / "index.html"]:
            if p.exists():
                return FileResponse(p, headers=NO_CACHE_HEADERS)
        out_index = FRONTEND_DIR / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Connect page building or not found"})

    @application.get("/market-system", include_in_schema=False)
    async def serve_market_system():
        for p in [FRONTEND_DIR / "out" / "market-system.html", FRONTEND_DIR / "out" / "market-system" / "index.html"]:
            if p.exists():
                return FileResponse(p, headers=NO_CACHE_HEADERS)
        out_index = FRONTEND_DIR / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Market System page building or not found"})

    @application.get("/favicon.ico", include_in_schema=False)
    async def serve_favicon():
        fav = FRONTEND_DIR / "favicon.ico"
        if fav.exists():
            return FileResponse(fav, headers=NO_CACHE_HEADERS)
        svg_favicon = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">💸</text></svg>'
        from fastapi.responses import Response
        return Response(content=svg_favicon, media_type="image/svg+xml", headers=NO_CACHE_HEADERS)

    # Static Assets Mounting (Direct filesystem mount without Swagger clutter)
    if FRONTEND_DIR.exists():
        from fastapi.staticfiles import StaticFiles
        out_dir = FRONTEND_DIR / "out"
        if (out_dir / "_app").exists():
            application.mount("/_app", StaticFiles(directory=str(out_dir / "_app")), name="svelte_static")
        if (out_dir / "_next").exists():
            application.mount("/_next", StaticFiles(directory=str(out_dir / "_next")), name="next_static")
        if (FRONTEND_DIR / "static" / "assets").exists():
            application.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "static" / "assets")), name="assets_static")
        elif (FRONTEND_DIR / "public" / "assets").exists():
            application.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "public" / "assets")), name="assets_public")
        elif (FRONTEND_DIR / "assets").exists():
            application.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets_legacy")
    else:
        print(f"WARNING: Frontend directory not found at {FRONTEND_DIR}")

    return application


app = create_app()
