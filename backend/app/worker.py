"""Dedicated background worker process for cron jobs, Redis Streams, and Playwright scrapers."""

import asyncio
from pathlib import Path
import signal

from app.config import get_settings
from app.scheduler import _document_queue_worker, scheduler
from app.utils.db_session import engine
from app.utils.http_client import close_http_client, init_http_client
from app.utils.logger import get_logger, setup_logging
from app.utils.redis import close_redis_pool

settings = get_settings()
setup_logging()
logger = get_logger("app.worker")


async def _initial_sync_and_warmup() -> None:
    try:
        from app.services.realtime_market_sync_service import RealtimeMarketSyncService
        svc = RealtimeMarketSyncService()
        count = await svc.sync_all_quotes()
        logger.info(f"Worker initial real-time quotes sync completed ({count} records).")
    except Exception as se:
        logger.warning(f"Worker initial real-time sync failed: {se}")

    try:
        from app.services.market_overview_service import MarketOverviewService
        ov_summary = await MarketOverviewService.warmup_all_overviews(force_refresh=False)
        logger.info(f"Worker market overview warmup completed: {ov_summary}")
    except Exception as oe:
        logger.warning(f"Worker market overview warmup failed: {oe}")

    try:
        from app.services.market_data_service import MarketDataService
        for hero_sym, hero_mkt in (("IHSG", "index"), ("SPX", "index"), ("USD/IDR", "forex")):
            await MarketDataService._strict_history(hero_sym, hero_mkt, "1wk", "1y", force_refresh=False)
    except Exception as he:
        logger.debug(f"Worker hero 1Y chart warmup skipped: {he}")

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
            tasks.append(MacroAdvisorService().get_advisor_recommendation(force_refresh=True, wait_for_llm=True))

        from app.services.sector_recap_service import SectorRecapService
        if SectorRecapService.needs_rollover_sync():
            tasks.append(SectorRecapService.build_and_sync_to_qdrant(backfill_years=True))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    except Exception as mw_err:
        logger.warning(f"Worker macro cache warmup skipped: {mw_err}")

    try:
        root_cache = Path(__file__).resolve().parent.parent / "cache"
        us_cache = list((root_cache / "us" / "fundamental").glob("*.json")) if (root_cache / "us" / "fundamental").exists() else []
        idx_cache = list((root_cache / "idx" / "fundamental").glob("*.json")) if (root_cache / "idx" / "fundamental").exists() else []
        if len(us_cache) == 0 or len(idx_cache) == 0:
            from app.services.yahoo_fundamental_service import YahooFundamentalService
            await YahooFundamentalService().sync_all_stock_fundamentals()
    except Exception as fe:
        logger.warning(f"Worker fundamental warmup failed: {fe}")


async def _startup_catchup() -> None:
    delay = getattr(settings, "TERNAK_NEWS_STARTUP_DELAY_SECONDS", 15)
    await asyncio.sleep(delay)
    try:
        from app.services.sector_service import SectorIntelligenceService
        await SectorIntelligenceService().check_and_run_daily_ternak_news_catchup()
    except Exception as exc:
        logger.error(f"Worker startup catch-up failed: {exc}")


async def _sync_ai_setup_loop() -> None:
    from app.services.admin_service import sync_ai_setup_from_redis
    from app.utils.llm_circuit_breaker import LLMCircuitBreaker
    while True:
        await asyncio.sleep(10)
        await sync_ai_setup_from_redis()
        await LLMCircuitBreaker.pull_shared_state()


async def run_worker() -> None:
    """Initialize pools, start APScheduler and Redis stream workers, and wait for shutdown."""
    logger.info("Starting IDX-Intel AI dedicated worker container...")
    await init_http_client()
    from app.services.admin_service import load_persisted_ai_setup
    await load_persisted_ai_setup()

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            pass

    warmup_task = asyncio.create_task(_initial_sync_and_warmup())
    catchup_task = asyncio.create_task(_startup_catchup())
    queue_task = asyncio.create_task(_document_queue_worker())
    ai_sync_task = asyncio.create_task(_sync_ai_setup_loop())
    scheduler.start()
    logger.info("Worker scheduler started.")

    try:
        await stop_event.wait()
    finally:
        logger.info("Shutting down IDX-Intel AI worker...")
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
        for t in (warmup_task, catchup_task, queue_task, ai_sync_task):
            t.cancel()
        await close_http_client()
        await close_redis_pool()
        await engine.dispose()
        logger.info("Worker stopped cleanly.")


if __name__ == "__main__":
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        pass
