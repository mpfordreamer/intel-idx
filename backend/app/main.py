import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import re
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from app.config import get_settings
from app.routers import (
    health_router,
    api_keys_router,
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
    broker_router,
    auth_router,
    admin_router,
)
from app.routers.api_keys import extract_api_token, render_swagger_docs_with_keygen
from app.routers.websocket_router import router as websocket_router
from app.utils.db_session import engine
from app.utils.http_client import init_http_client, close_http_client
from app.utils.redis import close_redis_pool

from app.utils.logger import get_logger, setup_logging
from app.scheduler import scheduler

settings = get_settings()
setup_logging()
logger = get_logger("app.main")


async def ensure_auth_schema(
    max_attempts: int | None = None,
    retry_delay: float = 2.5,
) -> bool:
    """Idempotently ensure SQLAlchemy tables, auth_accounts columns, seeds, and AI setup are ready."""
    from sqlalchemy import text
    from app.models import Base

    attempts = max_attempts if max_attempts is not None else (5 if str(settings.ENVIRONMENT).lower() == "production" else 1)
    attempts = max(1, attempts)

    for attempt in range(1, attempts + 1):
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                await conn.execute(text("ALTER TABLE IF EXISTS realtime_market_quotes ADD COLUMN IF NOT EXISTS custom_metrics JSONB DEFAULT '[]'::jsonb;"))
                await conn.execute(text("ALTER TABLE IF EXISTS realtime_market_quotes ALTER COLUMN market_cap TYPE VARCHAR(100);"))
                await conn.execute(text("ALTER TABLE IF EXISTS market_intelligence_snapshots ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS phone_number VARCHAR(25);"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT TRUE;"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS verification_token_hash VARCHAR(64);"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS verification_expires_at TIMESTAMP WITH TIME ZONE;"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS reset_token_hash VARCHAR(64);"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS reset_expires_at TIMESTAMP WITH TIME ZONE;"))
                await conn.execute(text("ALTER TABLE IF EXISTS auth_accounts ADD COLUMN IF NOT EXISTS auth_email_sent_at TIMESTAMP WITH TIME ZONE;"))
            logger.info("Database schema and patches verified (realtime_market_quotes, market_intelligence_snapshots, auth_accounts).")

            try:
                from app.services.auth_service import AuthService
                await AuthService.ensure_seed_accounts()
            except Exception as seed_exc:
                logger.warning(f"Auth seed check skipped: {seed_exc}")

            try:
                from app.services.admin_service import load_persisted_ai_setup
                await load_persisted_ai_setup()
            except Exception as ai_exc:
                logger.warning(f"Persisted AI setup load skipped: {ai_exc}")

            return True
        except Exception as dbe:
            err_lower = str(dbe).lower()
            is_transient = any(
                marker in err_lower
                for marker in (
                    "recovery mode",
                    "not yet accepting connections",
                    "connection refused",
                    "could not connect",
                    "timed out",
                    "timeout",
                )
            )
            if is_transient and attempt < attempts:
                logger.warning(
                    f"[STARTUP_SCHEMA_RETRY] Attempt {attempt}/{attempts} waiting for PostgreSQL readiness: {dbe}"
                )
                await asyncio.sleep(retry_delay)
                continue
            logger.error(
                f"[STARTUP_SCHEMA_ERROR] Database schema initialization failed after {attempt} attempt(s): {dbe}"
            )
            return False

    return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI Application Lifespan context manager.
    Handles startup initialization and graceful shutdown of async database connection pooling.
    """
    logger.info(
        "Starting AlterAI Market ID Service",
        environment=settings.ENVIRONMENT,
        debug=settings.DEBUG,
    )
    await init_http_client()
    await ensure_auth_schema()

    if settings.ENABLE_BACKGROUND_WORKER:
        async def _init_realtime_data_pipeline():
            try:
                from app.services.realtime_market_sync_service import RealtimeMarketSyncService
                svc = RealtimeMarketSyncService()
                count = await svc.sync_all_quotes()
                logger.info(f"Initial real-time quotes sync to PostgreSQL SSOT completed ({count} records).")
            except Exception as se:
                logger.warning(f"Initial real-time sync failed: {se}")

            from app.services.realtime_stream_service import start_1s_broadcaster_loop
            app.state.broadcaster_task = asyncio.create_task(start_1s_broadcaster_loop())
            logger.info("Real-time WebSocket market broadcaster started.")

            async def _startup_fundamental_check():
                await asyncio.sleep(5)
                try:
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

            async def _startup_macro_cache_warmup():
                await asyncio.sleep(3)
                try:
                    root_cache = Path(__file__).resolve().parent.parent / "cache"
                    idx_macro_file = root_cache / "idx" / "macro_subagent_latest.json"
                    us_macro_file = root_cache / "us" / "macro_subagent_latest.json"
                    comm_proxy_file = root_cache / "commodity" / "commodity_proxies_latest.json"

                    from app.services.hermes_service import HermesService
                    hermes = HermesService()

                    tasks = []
                    if not idx_macro_file.exists():
                        tasks.append(hermes.get_indonesian_macro_subagent(force_refresh=False))
                    if not us_macro_file.exists():
                        tasks.append(hermes.get_us_macro_subagent(force_refresh=False))
                    if not comm_proxy_file.exists():
                        tasks.append(hermes.get_commodity_equity_proxies(force_refresh=False))

                    from app.services.macro_advisor_service import MacroAdvisorService
                    from app.utils.async_file_cache import read_json_async

                    advisor_file = root_cache / "macro" / "macro_advisor_latest.json"
                    needs_advisor_warmup = True
                    if advisor_file.exists():
                        try:
                            existing_adv = await read_json_async(advisor_file)
                            needs_advisor_warmup = (
                                not MacroAdvisorService._is_valid_cached(existing_adv)
                                or not MacroAdvisorService._has_hermes_scores(existing_adv)
                            )
                        except Exception:
                            needs_advisor_warmup = True
                    if needs_advisor_warmup:
                        tasks.append(
                            MacroAdvisorService().get_advisor_recommendation(
                                force_refresh=False,
                                wait_for_llm=False,
                            )
                        )
                    from app.services.sector_recap_service import SectorRecapService
                    if SectorRecapService.needs_rollover_sync():
                        tasks.append(SectorRecapService.build_and_sync_to_qdrant(backfill_years=True))

                    if tasks:
                        logger.info(f"Pre-warming {len(tasks)} missing macro intelligence cache files on startup...")
                        await asyncio.gather(*tasks, return_exceptions=True)
                        logger.info("Macro intelligence startup cache warmup completed.")
                except Exception as mw_err:
                    logger.warning(f"Startup macro cache warmup check: {mw_err}")

            asyncio.create_task(_startup_macro_cache_warmup())

        asyncio.create_task(_init_realtime_data_pipeline())

        from app.scheduler import _document_queue_worker
        app.state.queue_worker_task = asyncio.create_task(_document_queue_worker())

        scheduler.start()
        logger.info("Background scheduler started (cron */5)")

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
    else:
        from app.services.realtime_stream_service import start_1s_broadcaster_loop
        app.state.broadcaster_task = asyncio.create_task(start_1s_broadcaster_loop())
        logger.info("API-only mode active (ENABLE_BACKGROUND_WORKER=false); WebSocket broadcaster started.")

    yield

    logger.info("Shutting down IDX-Intel AI Service... Closing database pool")
    if settings.ENABLE_BACKGROUND_WORKER:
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
    await close_http_client()
    await close_redis_pool()
    await engine.dispose()
    logger.info("Database pool closed gracefully")


OPENAPI_TAGS = [
    {"name": "Authentication & Account Portal", "description": "Web portal login, member registration, role-based profile & password editing, and session token verification."},
    {"name": "Developer API Keys", "description": "Self-service public API key creation, token verification, and revocation."},
    {"name": "Health", "description": "Service liveness, PostgreSQL connectivity, Redis queues, and runtime metrics."},
    {"name": "IDX Intelligence", "description": "Indonesia Stock Exchange (BEI) macro analysis, commodity proxies, conglomerates, and equity forensics."},
    {"name": "US Intelligence", "description": "Wall Street (S&P 500 & NASDAQ) macro indicators, sector rotations, congressional trades, and equity forensics."},
    {"name": "Global Macro and Commodities", "description": "Global market barometer, 12 physical commodities charts, macroeconomic regime, and session ticker feeds."},
    {"name": "Gold & Precious Metals Intelligence", "description": "Spot Gold (XAU/USD) fundamental drivers, simultaneous data arbitrage, and specialist council."},
    {"name": "Bitcoin & Crypto Intelligence", "description": "Bitcoin halving cycle, institutional ETF flows, macro-to-crypto sensitivity, and WhaleAlpha signals."},
    {"name": "News and Trading Council", "description": "Multi-asset financial news feeds, 2-year TradingView calendar, and automated What-If trading council."},
    {"name": "Broadcast & Multi-Channel Alerting", "description": "Outbound intelligence alerts, community mindset broadcasts, website feeds, and dynamic channel routing."},
    {"name": "AI Chatbot & Expert Personas", "description": "Interactive multi-persona AI advisory and Qdrant RAG knowledge base diagnostics."},
    {"name": "WhatsApp HTTP API (WAHA) Controller", "description": "WhatsApp session lifecycle, QR pairing, group discovery, and outbound text dispatch."},
    {"name": "WAHA Webhook", "description": "Inbound WhatsApp webhook handler for interactive bot commands."},
    {"name": "Monitoring & Scraping", "description": "Manual scraper triggers, distributed circuit breakers, DLQ inspection, and LLM tier health checks."},
    {"name": "Real-Time WebSocket", "description": "1-second full-duplex WebSocket streaming endpoint for live market ticks."},
]


NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}

FRONTEND_PAGE_ROUTES: dict[str, tuple[str, ...]] = {
    "/login": ("login",),
    "/register": ("register",),
    "/forgot-password": ("forgot-password",),
    "/reset-password": ("reset-password",),
    "/verify-email": ("verify-email",),
    "/account": ("account",),
    "/account/password": ("account/password",),
    "/chat": ("chat",),
    "/demo": ("demo",),
    "/stocks": ("stocks", "terminal", "markets", "market-system"),
    "/connect": ("connect",),
    "/donate": ("donate",),
    "/terminal": ("terminal",),
    "/terminal/idx": ("terminal/idx",),
    "/terminal/us": ("terminal/us",),
    "/terminal/crypto": ("terminal/crypto",),
    "/terminal/commodities": ("terminal/commodities",),
    "/terminal/gold": ("terminal/gold",),
    "/terminal/macro": ("terminal/macro",),
    "/markets": ("markets",),
    "/markets/idx": ("markets/idx",),
    "/markets/us": ("markets/us",),
    "/markets/crypto": ("markets/crypto",),
    "/markets/commodities": ("markets/commodities",),
    "/markets/gold": ("markets/gold",),
    "/markets/macro": ("markets/macro",),
    "/market-system": ("market-system",),
    "/gold-analysis": ("gold-analysis",),
    "/broker-analysis": ("broker-analysis",),
    "/news": ("news",),
    "/api-docs": ("docs",),
    "/admin": ("admin",),
}

_ARTICLE_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def _resolve_frontend_dir(override: Path | None = None) -> Path:
    if override is not None:
        return override
    container_dir = Path("/frontend")
    if container_dir.exists():
        return container_dir
    return Path(__file__).resolve().parent.parent.parent / "frontend"


def _find_frontend_html(frontend_dir: Path, slugs: tuple[str, ...], fallback_to_index: bool = True) -> Path | None:
    out_dir = frontend_dir / "out"
    for slug in slugs:
        for candidate in (out_dir / f"{slug}.html", out_dir / slug / "index.html"):
            if candidate.exists():
                return candidate
    if fallback_to_index:
        out_index = out_dir / "index.html"
        if out_index.exists():
            return out_index
    return None


def _mount_static_assets(application: FastAPI, frontend_dir: Path) -> None:
    if not frontend_dir.exists():
        logger.warning(f"Frontend directory not found at {frontend_dir}; serving API routes only until built.")
        return

    out_dir = frontend_dir / "out"
    for url_path, dir_path, name in (
        ("/_app", out_dir / "_app", "svelte_static"),
        ("/_next", out_dir / "_next", "next_static"),
    ):
        if dir_path.exists():
            application.mount(url_path, StaticFiles(directory=str(dir_path)), name=name)

    for assets_dir in (
        out_dir / "assets",
        frontend_dir / "static" / "assets",
        frontend_dir / "public" / "assets",
        frontend_dir / "assets",
    ):
        if assets_dir.exists():
            application.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets_static")
            break

    for downloads_dir in (
        out_dir / "downloads",
        frontend_dir / "static" / "downloads",
        frontend_dir / "public" / "downloads",
    ):
        if downloads_dir.exists():
            application.mount("/downloads", StaticFiles(directory=str(downloads_dir)), name="downloads_static")
            break


def create_app(frontend_dir: Path | None = None) -> FastAPI:
    """
    Factory function for FastAPI application instance.
    """
    application = FastAPI(
        title="AlterAI Market ID Enterprise API",
        description=(
            "Multi-asset capital market intelligence REST & WebSocket API for AlterAI Market ID covering IDX (BEI), "
            "Wall Street, Global Macro, Precious Metals, Crypto, and automated multi-channel alerts."
        ),
        version="1.0.0",
        openapi_tags=OPENAPI_TAGS,
        docs_url=None,
        lifespan=lifespan,
    )

    def _custom_openapi():
        if application.openapi_schema:
            return application.openapi_schema
        schema = get_openapi(
            title=application.title,
            version=application.version,
            description=application.description,
            routes=application.routes,
            tags=OPENAPI_TAGS,
        )
        components = schema.setdefault("components", {})
        security_schemes = components.setdefault("securitySchemes", {})
        security_schemes["BearerAuth"] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "API Key (idx_live_...)",
        }
        security_schemes["ApiKeyHeaderAuth"] = {
            "type": "apiKey",
            "in": "header",
            "name": "X-Api-Key",
        }
        schema["security"] = [{"BearerAuth": []}, {"ApiKeyHeaderAuth": []}]
        application.openapi_schema = schema
        return application.openapi_schema

    application.openapi = _custom_openapi  # type: ignore[method-assign]

    # Base list of allowed local development & production origins
    allowed_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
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
        from app.services.auth_service import decode_access_token, extract_bearer_or_cookie_token
        from app.utils.activity_logger import (
            log_activity,
            record_user_request_telemetry,
            reset_current_actor_username,
            set_current_actor_username,
        )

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
        api_key_headers: dict[str, str] = {}

        actor_username: str | None = None
        try:
            raw_web_tok = extract_bearer_or_cookie_token(request)
            if raw_web_tok and raw_web_tok.count(".") == 2:
                web_claims = decode_access_token(raw_web_tok)
                if web_claims and web_claims.get("username"):
                    actor_username = str(web_claims["username"]).strip().lower()
        except Exception:
            actor_username = None
        actor_ctx = set_current_actor_username(actor_username)

        if path.startswith("/api/v1/") and not path.startswith(("/api/v1/developer/", "/api/v1/auth/")):
            raw_x_api_key = request.headers.get("x-api-key")
            supplied_token = extract_api_token(
                authorization=request.headers.get("authorization"),
                x_api_key=raw_x_api_key,
            )
            is_valid_web_jwt = False
            looks_like_jwt = bool(supplied_token and not raw_x_api_key and supplied_token.count(".") == 2)
            if looks_like_jwt:
                from app.services.auth_service import decode_access_token
                is_valid_web_jwt = decode_access_token(supplied_token or "") is not None

            should_check_api_key = (
                bool(raw_x_api_key)
                or (not is_valid_web_jwt and (settings.REQUIRE_PUBLIC_API_KEY or (bool(supplied_token) and not looks_like_jwt)))
            )
            if should_check_api_key:
                from app.services.api_key_service import ApiKeyService
                auth_result = await ApiKeyService().verify_and_track(supplied_token or "")
                if not auth_result.get("valid"):
                    return JSONResponse(
                        status_code=401,
                        content={"status": "error", "detail": auth_result.get("detail", "Unauthorized API key")},
                    )
                if not auth_result.get("allowed"):
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": "60", "X-RateLimit-Remaining": "0"},
                        content={"status": "error", "detail": auth_result.get("detail", "Rate limit exceeded")},
                    )
                api_key_headers = {
                    "X-RateLimit-Limit": str(auth_result.get("limit", 60)),
                    "X-RateLimit-Remaining": str(auth_result.get("remaining", 0)),
                }

        try:
            response = await call_next(request)
            for hdr_k, hdr_v in api_key_headers.items():
                response.headers[hdr_k] = hdr_v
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
            reset_current_actor_username(actor_ctx)
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "detail": "Internal Server Error. Exception captured in structured logs.",
                    "path": path,
                },
            )

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)

        # Ignore static asset requests to prevent log noise
        if (
            path.startswith(("/assets", "/_app", "/_next"))
            or path.endswith((".ico", ".png", ".webp", ".svg", ".woff2", ".css", ".js"))
        ):
            reset_current_actor_username(actor_ctx)
            return response

        log_activity(
            label="[IP_DETECTION]",
            summary=f"HTTP {method} {path} -> {response.status_code}",
            details={
                "ip": client_ip,
                "method": method,
                "path": path,
                "status": response.status_code,
                "latency": f"{duration_ms}ms",
                "user": actor_username,
            },
        )
        if actor_username and path.startswith("/api/v1/") and not path.startswith("/api/v1/admin/"):
            asyncio.create_task(
                record_user_request_telemetry(
                    username=actor_username,
                    ip_address=client_ip,
                    method=method,
                    path=path,
                    status_code=response.status_code,
                    latency_ms=duration_ms,
                )
            )
        reset_current_actor_username(actor_ctx)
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
    application.include_router(api_keys_router)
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
    application.include_router(broker_router)
    application.include_router(auth_router)
    application.include_router(admin_router)
    application.include_router(websocket_router)

    resolved_frontend_dir = _resolve_frontend_dir(frontend_dir)

    @application.get("/docs", include_in_schema=False)
    async def custom_swagger_ui():
        return render_swagger_docs_with_keygen()

    @application.get("/", summary="AlterAI Market ID Home & API Root", include_in_schema=False)
    async def root_index():
        out_index = resolved_frontend_dir / "out" / "index.html"
        if out_index.exists():
            return FileResponse(out_index, headers=NO_CACHE_HEADERS)
        legacy_index = resolved_frontend_dir / "index.html"
        if legacy_index.exists():
            return FileResponse(legacy_index, headers=NO_CACHE_HEADERS)
        return JSONResponse(
            status_code=200,
            content={
                "service": "AlterAI Market ID Enterprise API",
                "version": "1.0.0",
                "edition": "Merah Putih Edition",
                "docs_url": "/docs",
                "health_url": "/health",
            },
        )

    def _build_page_handler(slugs: tuple[str, ...]):
        async def _serve_page():
            html_file = _find_frontend_html(resolved_frontend_dir, slugs)
            if html_file is not None:
                return FileResponse(html_file, headers=NO_CACHE_HEADERS)
            return JSONResponse(status_code=404, content={"detail": "Frontend page not built yet"})

        return _serve_page

    for route_path, slug_candidates in FRONTEND_PAGE_ROUTES.items():
        application.get(route_path, include_in_schema=False)(_build_page_handler(slug_candidates))

    @application.get("/articles/{slug}", include_in_schema=False)
    async def serve_article(slug: str):
        if not _ARTICLE_SLUG_RE.match(slug):
            return JSONResponse(status_code=404, content={"detail": "Article not found"})
        html_file = _find_frontend_html(resolved_frontend_dir, (f"articles/{slug}",), fallback_to_index=True)
        if html_file is not None:
            return FileResponse(html_file, headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Article not found"})

    def _find_frontend_root_file(filename: str) -> Path | None:
        for candidate in (
            resolved_frontend_dir / "out" / filename,
            resolved_frontend_dir / "static" / filename,
            resolved_frontend_dir / filename,
        ):
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    @application.get("/manifest.webmanifest", include_in_schema=False)
    async def serve_webmanifest():
        manifest_file = _find_frontend_root_file("manifest.webmanifest")
        if manifest_file is not None:
            return FileResponse(manifest_file, media_type="application/manifest+json", headers=NO_CACHE_HEADERS)
        return JSONResponse(status_code=404, content={"detail": "Web manifest not found"})

    @application.get("/sw.js", include_in_schema=False)
    async def serve_service_worker():
        sw_file = _find_frontend_root_file("sw.js")
        if sw_file is not None:
            return FileResponse(
                sw_file,
                media_type="application/javascript",
                headers={**NO_CACHE_HEADERS, "Service-Worker-Allowed": "/"},
            )
        return JSONResponse(status_code=404, content={"detail": "Service worker not found"})

    @application.get("/favicon.ico", include_in_schema=False)
    async def serve_favicon():
        for fav in (
            resolved_frontend_dir / "out" / "favicon.ico",
            resolved_frontend_dir / "static" / "favicon.ico",
            resolved_frontend_dir / "out" / "assets" / "logos" / "aimarket-favicon.png",
            resolved_frontend_dir / "static" / "assets" / "logos" / "aimarket-favicon.png",
            resolved_frontend_dir / "out" / "assets" / "logos" / "aimarket-logo.webp",
            resolved_frontend_dir / "static" / "assets" / "logos" / "aimarket-logo.webp",
            resolved_frontend_dir / "favicon.ico",
        ):
            if fav.exists():
                mtype = "image/png" if fav.suffix == ".png" else ("image/webp" if fav.suffix == ".webp" else "image/x-icon")
                return FileResponse(fav, media_type=mtype, headers=NO_CACHE_HEADERS)
        svg_favicon = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><text y=".9em" font-size="90">A</text></svg>'
        return Response(content=svg_favicon, media_type="image/svg+xml", headers=NO_CACHE_HEADERS)

    _mount_static_assets(application, resolved_frontend_dir)

    return application


app = create_app()
