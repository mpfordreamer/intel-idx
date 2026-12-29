import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime, timezone, timedelta

from app.scrapers.idx_announcement_scraper import IDXAnnouncementScraper
from app.scrapers.google_news_rss_scraper import GoogleNewsRSSScraper
from app.scrapers.cnbc_rss_scraper import CNBCRSSScraper
from app.scrapers.kontan_rss_scraper import KontanRSSScraper
from app.scrapers.tradingview_news_scraper import TradingViewNewsScraper
from app.scrapers.yahoo_finance_scraper import YahooFinanceScraper
from app.scrapers.idx_channel_scraper import IDXChannelScraper
from app.scrapers.cnbc_global_scraper import CNBCGlobalScraper
from app.scrapers.crypto_news_scraper import CryptoNewsScraper
from app.scrapers.gold_news_scraper import GoldNewsScraper
from app.scrapers.marketwatch_rss_scraper import MarketWatchRSSScraper
from app.schemas.event_schema import ScrapedRawDocument
from app.services.agent import AgentExecutionService
from app.services.sector_mapping import is_valid_single_stock_ticker, is_non_us_global_market
from app.utils.logger import get_logger
from app.utils.redis_stream import (
    init_stream_consumer_group,
    enqueue_document_to_stream,
    dequeue_documents_from_stream,
    ack_document_in_stream,
    move_to_dlq,
    get_stream_stats,
)

logger = get_logger("app.scheduler")

# Instantiate working scrapers
scrapers = [
    IDXAnnouncementScraper(),
    GoogleNewsRSSScraper(),
    CNBCRSSScraper(),
    KontanRSSScraper(),
    TradingViewNewsScraper(),
    YahooFinanceScraper(),
    IDXChannelScraper(),
    CNBCGlobalScraper(),
    CryptoNewsScraper(),
    GoldNewsScraper(),
    MarketWatchRSSScraper(),
]

# In-memory fallback queue if Redis is temporarily unreachable
DOCUMENT_QUEUE: asyncio.Queue = asyncio.Queue()


MAX_CONCURRENT_STREAM_WORKERS = 3
_stream_worker_semaphore = asyncio.Semaphore(MAX_CONCURRENT_STREAM_WORKERS)


async def _process_stream_item(msg_id: str, doc: ScrapedRawDocument):
    """Processes a single scraped document concurrently under semaphore protection."""
    async with _stream_worker_semaphore:
        logger.info(f"Concurrent worker processing [{msg_id}]: {doc.ticker} - {doc.title[:60]}")
        try:
            await AgentExecutionService.process_document(doc)
            await ack_document_in_stream(msg_id)
        except Exception as proc_err:
            logger.error(f"AI Pipeline failed for {doc.ticker} ({msg_id}): {proc_err}")
            await move_to_dlq(msg_id, doc, str(proc_err))


async def _document_queue_worker():
    """
    Consumes scraped documents concurrently via Redis Stream Consumer Group (At-Least-Once Delivery).
    Uses a semaphore-bounded pool (up to 3 concurrent items) for a 300% throughput boost
    while protecting downstream LLM token quotas.
    Falls back to in-memory queue if Redis is temporarily offline.
    """
    logger.info("Background persistent Redis Stream concurrent worker pool (3 workers) started.")
    await init_stream_consumer_group()

    while True:
        try:
            # 1. Primary: Dequeue batch from persistent Redis Stream
            stream_items = await dequeue_documents_from_stream(count=MAX_CONCURRENT_STREAM_WORKERS, block_ms=1500)
            if stream_items:
                tasks = [_process_stream_item(msg_id, doc) for msg_id, doc in stream_items]
                await asyncio.gather(*tasks, return_exceptions=True)
                continue

            # 2. Fallback: Process any in-memory queue items
            if not DOCUMENT_QUEUE.empty():
                doc = DOCUMENT_QUEUE.get_nowait()
                logger.info(f"Worker dequeued document from in-memory fallback queue: {doc.ticker}")
                try:
                    await AgentExecutionService.process_document(doc)
                except Exception as e:
                    logger.error("AI Pipeline failed in in-memory worker", error=str(e))
                finally:
                    DOCUMENT_QUEUE.task_done()
                continue

            # Short sleep when both queues are empty to yield execution loop
            await asyncio.sleep(0.5)

        except asyncio.CancelledError:
            logger.info("Background worker cancelled.")
            break
        except Exception as e:
            logger.error(f"Error in document worker loop: {e}")
            await asyncio.sleep(1.0)


async def run_all_scrapers():
    """
    Executes all active scrapers asynchronously and collects the results.
    Pushes documents to persistent Redis Stream with fallback to in-memory queue.
    """
    logger.info("Starting automated scraping cycle...")
    
    tasks = [scraper.scrape() for scraper in scrapers]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    total_docs = 0
    cutoff_utc = datetime.now(timezone.utc) - timedelta(hours=36)
    docs_to_process = []

    for idx, res in enumerate(results):
        if isinstance(res, Exception):
            logger.error(f"Scraper {scrapers[idx].source_name} failed with exception: {res}")
        elif isinstance(res, list):
            logger.info(f"Scraper {scrapers[idx].source_name} scraped {len(res)} documents.")
            total_docs += len(res)
            
            # Filter documents published within the last 36 hours (covers overnight & after-hours)
            for doc in res:
                try:
                    pub_dt = doc.publication_date
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    else:
                        pub_dt = pub_dt.astimezone(timezone.utc)

                    if pub_dt >= cutoff_utc:
                        if is_valid_single_stock_ticker(doc.ticker):
                            # Drop foreign non-US articles from global scrapers
                            if doc.source_name in ("YAHOO_FINANCE_REALTIME", "TRADINGVIEW_REALTIME", "CNBC_GLOBAL", "CNBC_US"):
                                if is_non_us_global_market(title=doc.title, text=doc.raw_text or ""):
                                    logger.info(
                                        f"Scheduler dropped foreign non-US market article: {doc.ticker} - {doc.title}"
                                    )
                                    continue
                            docs_to_process.append(doc)
                        else:
                            logger.debug(
                                f"Scheduler skipped non-stock document from AI single-stock queue: {doc.ticker} - {doc.title}"
                            )
                except Exception as e:
                    logger.warning(f"Failed to parse date for {doc.ticker}: {e}")

    if docs_to_process:
        # In-batch deduplication to prevent enqueueing the same article multiple times
        unique_batch = []
        seen_in_batch = set()
        for doc in docs_to_process:
            clean_url = (doc.source_url or "").split("?")[0].strip()
            key = (doc.ticker.upper(), clean_url or doc.title.strip().lower())
            if key not in seen_in_batch:
                seen_in_batch.add(key)
                unique_batch.append(doc)

        logger.info(f"Enqueueing {len(unique_batch)} unique documents for background AI processing (from {len(docs_to_process)} raw).")
        for doc in unique_batch:
            enqueued_id = await enqueue_document_to_stream(doc)
            if not enqueued_id:
                DOCUMENT_QUEUE.put_nowait(doc)
        
    logger.info(f"Finished scraping cycle. Total documents fetched: {total_docs}")


# Global scheduler instance
scheduler = AsyncIOScheduler()


async def log_heartbeat():
    stats = await get_stream_stats()
    logger.info(
        f"System heartbeat: Idle and waiting for next scrape... "
        f"Stream length: {stats.get('queue_length', 0)} | Pending: {stats.get('pending_entries', 0)} | "
        f"Fallback queue: {DOCUMENT_QUEUE.qsize()}"
    )


async def dispatch_post_commodity_promo_if_due(
    commodity_result: dict | None = None,
    delay_seconds: float = 12.0,
    require_redis_check: bool = False,
) -> dict:
    """Send AlterAI Market promo 3x/week (Mon/Wed/Fri WIB) right after Commodity Briefing succeeds."""
    from datetime import datetime, timedelta, timezone
    from app.utils.redis import get_redis_client

    wib_now = datetime.now(timezone(timedelta(hours=7)))
    wib_today = wib_now.strftime("%Y-%m-%d")

    if wib_now.weekday() not in (0, 2, 4):
        return {"dispatched": False, "reason": "not_promo_weekday", "date_wib": wib_today}
    if not isinstance(commodity_result, dict) or not commodity_result.get("delivered"):
        return {"dispatched": False, "reason": "commodity_not_delivered", "date_wib": wib_today}

    redis_key = f"broadcast:app_promo_sent:{wib_today}"
    r = None
    try:
        r = await get_redis_client()
        if r and await r.get(redis_key):
            return {"dispatched": False, "reason": "already_sent_today", "date_wib": wib_today}
    except Exception as exc:
        logger.debug(f"App promo idempotency check skipped: {exc}")
        r = None

    if require_redis_check and not r:
        return {"dispatched": False, "reason": "redis_unavailable_for_catchup", "date_wib": wib_today}

    if delay_seconds > 0:
        await asyncio.sleep(delay_seconds)

    from app.services.broadcast_service import BroadcastService

    res = await BroadcastService().broadcast_multichannel(category="announcements", channels=["whatsapp"])
    delivered = bool(getattr(res, "status", "") in ("success", "partial_success"))
    if delivered and r:
        try:
            await r.set(redis_key, "1", ex=172800)
        except Exception as exc:
            logger.debug(f"App promo idempotency write skipped: {exc}")
    return {"dispatched": delivered, "status": getattr(res, "status", "unknown"), "date_wib": wib_today}


async def scheduled_ternak_news_daily():
    """
    Automated daily scheduled broadcast for Ternak Saham News (Global Macro & Commodities).
    Executes every day at configured WIB morning hour, followed on Mon/Wed/Fri by AlterAI Market promo.
    """
    logger.info("Executing scheduled daily Ternak Saham News broadcast...")
    try:
        from app.services.sector_service import SectorIntelligenceService
        service = SectorIntelligenceService()
        result = await service.generate_and_dispatch_daily_ternak_news(session_name="Morning Commodity Briefing")
        logger.info(f"Daily Ternak Saham News broadcast completed: {result}")
        promo_res = await dispatch_post_commodity_promo_if_due(result)
        logger.info(f"Post-commodity AlterAI Market promo check: {promo_res}")
    except Exception as e:
        logger.error(f"Failed to execute scheduled daily Ternak Saham News broadcast: {e}")


scheduler.add_job(log_heartbeat, 'interval', minutes=1)
scheduler.add_job(run_all_scrapers, 'cron', minute='*/5')


_WEEKEND_POLL_INTERVAL_SECONDS = 1800.0
_last_weekend_quote_sync_ts = 0.0
_last_weekend_overview_ts = 0.0


async def scheduled_realtime_market_quotes_sync():
    """
    Background cronjob executing every 60 seconds (throttled to 30m on weekends).
    Fetches latest multi-asset quotes and synchronizes them into PostgreSQL table
    `realtime_market_quotes` using ACID upserts, followed by Redis L1 cache refresh.
    """
    global _last_weekend_quote_sync_ts
    import time
    from app.utils.yahoo_rate_limiter import is_equity_weekend_closed

    if is_equity_weekend_closed():
        now_mono = time.monotonic()
        if _last_weekend_quote_sync_ts > 0 and (now_mono - _last_weekend_quote_sync_ts) < _WEEKEND_POLL_INTERVAL_SECONDS:
            return {"skipped": True, "reason": "weekend_throttle"}
        _last_weekend_quote_sync_ts = now_mono

    try:
        from app.services.realtime_market_sync_service import RealtimeMarketSyncService
        service = RealtimeMarketSyncService()
        count = await service.sync_all_quotes()
        logger.debug(f"Cronjob: Synchronized {count} market quotes to PostgreSQL.")
    except Exception as e:
        logger.warning(f"Cronjob failed to sync market quotes to PostgreSQL: {e}")


scheduler.add_job(
    scheduled_realtime_market_quotes_sync,
    'interval',
    seconds=180,
    id="sync_realtime_market_quotes",
    replace_existing=True,
    misfire_grace_time=30,
)



async def scheduled_commodity_price_refresh():
    """
    Refreshes real-time world commodity prices (Yahoo Finance API + Markets Insider) every 5 minutes.
    Updates Redis cache and persistent disk cache backend/cache/macro/live_commodities_prices.json.
    """
    logger.info("Refreshing real-time world commodity prices...")
    try:
        from app.services.sector_service import SectorIntelligenceService
        data = await SectorIntelligenceService.fetch_trading_economics_commodities(force_refresh=True)
        logger.info(f"Commodity prices refreshed successfully ({len(data)} items updated).")
    except Exception as e:
        logger.warning(f"Failed to refresh commodity prices: {e}")


scheduler.add_job(
    scheduled_commodity_price_refresh,
    'cron',
    minute='*/5',
    id="refresh_live_commodity_prices",
    replace_existing=True,
)


async def scheduled_whale_big_transactions_monitor():
    """
    Background cronjob executing every 5 minutes.
    Monitors all tracked institutional crypto whales for new big transactions (>= $100k).
    Deduplicates via Redis (zero-spam) and dispatches multi-channel alerts to WhatsApp,
    Telegram, Discord, and Website feed when a new large transaction occurs.
    """
    logger.debug("Executing 5-minute WhaleAlpha Big Transactions Monitor...")
    try:
        from app.services.crypto_screener_service import CryptoScreenerService
        count = await CryptoScreenerService.detect_and_dispatch_new_big_whale_transactions(min_amount_usd=100000.0)
        if count > 0:
            logger.info(f"WhaleAlpha 5-min cron: Dispatched {count} new big transaction alert(s).")
    except Exception as e:
        logger.warning(f"WhaleAlpha 5-min cron monitor error: {e}")


scheduler.add_job(
    scheduled_whale_big_transactions_monitor,
    'cron',
    minute='*/5',
    id="whale_big_transactions_monitor",
    replace_existing=True,
    misfire_grace_time=60,
)
logger.info("Scheduled 5-minute WhaleAlpha Big Transactions Cronjob (minute='*/5')")

from app.config import get_settings
_settings = get_settings()
if getattr(_settings, "TERNAK_NEWS_DAILY_ENABLED", True):
    _utc_hour = (_settings.TERNAK_NEWS_CRON_HOUR_WIB - 7) % 24
    scheduler.add_job(
        scheduled_ternak_news_daily,
        'cron',
        hour=_utc_hour,
        minute=_settings.TERNAK_NEWS_CRON_MINUTE_WIB,
        id="ternak_news_daily_broadcast",
        replace_existing=True,
        misfire_grace_time=36000,
    )
    logger.info(
        f"Scheduled daily Ternak Saham News at {_settings.TERNAK_NEWS_CRON_HOUR_WIB:02d}:{_settings.TERNAK_NEWS_CRON_MINUTE_WIB:02d} WIB ({_utc_hour:02d}:{_settings.TERNAK_NEWS_CRON_MINUTE_WIB:02d} UTC)"
    )


async def scheduled_daily_macro_intelligence_sync():
    """
    Automated daily cron sync executing at 06:00 WIB (23:00 UTC).
    Pre-computes and refreshes persistent disk cache:
    1. IDX Macro Subagent: backend/cache/idx/macro_subagent_latest.json
    2. Commodity Proxies Radar: backend/cache/commodity/commodity_proxies_latest.json
    3. US Macro Subagent: backend/cache/us/macro_subagent_latest.json
    """
    logger.info("Executing scheduled daily Macro Intelligence Sync (06:00 WIB)...")
    try:
        from app.services.hermes_service import HermesService
        hermes = HermesService()
        idx_res = await hermes.get_indonesian_macro_subagent(force_refresh=True)
        comm_res = await hermes.get_commodity_equity_proxies(force_refresh=True)
        us_res = await hermes.get_us_macro_subagent(force_refresh=True)
        logger.info(
            f"Daily Macro Intelligence Sync completed: "
            f"IDX Score={idx_res.get('composite_macro_score')}, "
            f"Commodities={len(comm_res.get('commodities', []))}, "
            f"US Score={us_res.get('composite_macro_score')}"
        )
        return {
            "status": "success",
            "synced": ["idx", "commodity", "us"],
            "idx_score": idx_res.get('composite_macro_score'),
            "commodities_count": len(comm_res.get('commodities', [])),
            "us_score": us_res.get('composite_macro_score'),
        }
    except Exception as e:
        logger.error(f"Failed to execute daily Macro Intelligence Sync: {e}")
        return {"status": "error", "error": str(e)}


# Schedule daily macro intelligence sync at 06:00 WIB (23:00 UTC)
scheduler.add_job(
    scheduled_daily_macro_intelligence_sync,
    'cron',
    hour=23,  # 23:00 UTC = 06:00 WIB
    minute=0,
    id="daily_macro_intelligence_sync",
    replace_existing=True,
    misfire_grace_time=3600,
)
logger.info("Scheduled daily Macro Intelligence Sync at 06:00 WIB (23:00 UTC)")


async def scheduled_weekly_macro_baseline_sync():
    """
    Automated weekly cron sync executing every 1 week (Monday 06:15 WIB / Sunday 23:15 UTC).
    Archives historical Week-over-Week macro comparison snapshots to JSONL files:
    - backend/cache/idx/macro_weekly_history.jsonl
    - backend/cache/us/macro_weekly_history.jsonl
    """
    logger.info("Executing scheduled weekly Macro Baseline Archive Sync (every 1 week)...")
    try:
        from app.services.hermes_service import HermesService
        hermes = HermesService()
        res = await hermes.archive_weekly_macro_baseline()
        logger.info(f"Weekly Macro Baseline Archive Sync completed: {res}")
        return res
    except Exception as e:
        logger.error(f"Failed to execute weekly Macro Baseline Archive Sync: {e}")
        return {"status": "error", "error": str(e)}


# Schedule weekly macro baseline comparison sync every 1 week (Monday 06:15 WIB = Sunday 23:15 UTC)
scheduler.add_job(
    scheduled_weekly_macro_baseline_sync,
    'cron',
    day_of_week='sun',
    hour=23,
    minute=15,
    id="weekly_macro_baseline_sync",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled weekly Macro Baseline Comparison Sync every 1 week (Mon 06:15 WIB / Sun 23:15 UTC)")


async def scheduled_commodity_radar_idx_morning_sync():
    """
    Automated daily morning cron sync executing at 06:30 WIB (23:30 UTC).
    Refreshes physical commodity quotes and Commodity Radar for IDX stocks
    (backend/cache/commodity/commodity_proxies_latest.json) ahead of IDX market open.
    """
    logger.info("Executing scheduled morning Commodity Radar for IDX Sync (06:30 WIB)...")
    try:
        from app.services.hermes_service import HermesService
        hermes = HermesService()
        comm_res = await hermes.get_commodity_equity_proxies(force_refresh=True)
        count = len(comm_res.get("commodities", []))
        logger.info(f"Morning Commodity Radar for IDX Sync completed ({count} commodities refreshed).")
        return {"status": "success", "commodities_count": count}
    except Exception as e:
        logger.error(f"Failed to execute morning Commodity Radar for IDX Sync: {e}")
        return {"status": "error", "error": str(e)}


# Schedule morning Commodity Radar for IDX sync every day at 06:30 WIB (23:30 UTC)
scheduler.add_job(
    scheduled_commodity_radar_idx_morning_sync,
    'cron',
    hour=23,  # 23:30 UTC = 06:30 WIB
    minute=30,
    id="commodity_radar_idx_morning_sync",
    replace_existing=True,
    misfire_grace_time=3600,
)
logger.info("Scheduled morning Commodity Radar for IDX Sync every day at 06:30 WIB (23:30 UTC)")


async def scheduled_ternak_weekly_radar():
    """
    Weekly automated broadcast pipeline for Ternak Saham News Sector Radar:
    Executes every Sunday at 19:30 WIB (12:30 UTC) before trading week opens on Monday.
    """
    logger.info("Executing scheduled Sunday Weekly Ternak Saham News Sector Radar...")
    try:
        from app.services.sector_service import SectorIntelligenceService
        service = SectorIntelligenceService()
        result = await service.generate_and_dispatch_weekly_sector_radar()
        logger.info(f"Sunday Weekly Sector Radar broadcast completed: {result}")
    except Exception as e:
        logger.error(f"Failed to execute scheduled Sunday Weekly Sector Radar broadcast: {e}")


# Schedule Sunday Weekly Sector Radar at 19:30 WIB (12:30 UTC)
scheduler.add_job(
    scheduled_ternak_weekly_radar,
    'cron',
    day_of_week='sun',
    hour=12,
    minute=30,
    id="ternak_news_weekly_broadcast",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled Sunday Weekly Ternak Saham News Sector Radar at 19:30 WIB (12:30 UTC)")


async def scheduled_daily_macro_news_and_calendar():
    """
    Daily automated scraping pipeline for Macro & Commodities Intelligence:
    Executes once every 1 day at 06:00 WIB (23:00 UTC) to refresh macro news and economic calendar.
    """
    logger.info("Executing scheduled daily Macro News and Calendar scrape...")
    try:
        from app.services.trading_council_service import TradingCouncilService
        council_svc = TradingCouncilService()
        await council_svc.sync_calendar_events_with_live_data(force_live=True)
        logger.info("Daily Macro Calendar dynamic synchronization completed.")
    except Exception as e:
        logger.warning(f"Failed daily Macro Calendar sync: {e}")

    try:
        from app.services.macro_service import MacroService
        macro_svc = MacroService()
        await macro_svc.get_news()
        logger.info("Daily Macro News cache refreshed.")
    except Exception as e:
        logger.warning(f"Failed daily Macro News scrape: {e}")


# Schedule once every 1 day at 06:00 WIB (23:00 UTC)
scheduler.add_job(
    scheduled_daily_macro_news_and_calendar,
    'cron',
    hour=23,
    minute=0,
    id="daily_macro_news_and_calendar_scrape",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled daily Macro News & Calendar scrape once every 1 day at 06:00 WIB (23:00 UTC)")


async def scheduled_monthly_fundamentals_sync():
    """
    Monthly background job executing on the 1st of every month at 02:00 WIB (19:00 UTC on previous day).
    Synchronizes fundamental multiples (P/E, forward P/E, PEG, PBV, ROE, DER, net margin, div yield, market cap)
    for US and IDX equities using Yahoo Finance v10 API into PostgreSQL table realtime_market_quotes.
    """
    logger.info("Executing scheduled monthly stock fundamentals sync from Yahoo Finance...")
    try:
        from app.services.yahoo_fundamental_service import YahooFundamentalService
        service = YahooFundamentalService()
        count = await service.sync_all_stock_fundamentals()
        logger.info(f"Monthly fundamental sync complete: {count} stocks updated.")
    except Exception as e:
        logger.error(f"Failed to execute monthly fundamental sync: {e}")


# Schedule monthly fundamental sync on Day 1 of each month at 02:00 WIB (19:00 UTC)
scheduler.add_job(
    scheduled_monthly_fundamentals_sync,
    'cron',
    day=1,
    hour=16,
    minute=0,
    id="monthly_fundamentals_sync",
    replace_existing=True,
    misfire_grace_time=86400,
)
logger.info("Scheduled Monthly Stock Fundamentals Sync on Day 1 at 00:00 UTC+8 (16:00 UTC)")


async def scheduled_daily_market_rollover():
    """
    Automated daily market day-change rollover job.
    Executes at 00:01 WIB (17:01 UTC) at the start of each calendar trading day.
    """
    logger.info("Executing scheduled daily market day-change rollover...")
    try:
        from app.services.realtime_market_sync_service import RealtimeMarketSyncService
        service = RealtimeMarketSyncService()
        result = await service.execute_daily_rollover()
        logger.info(f"Daily market rollover completed successfully: {result}")
    except Exception as e:
        logger.error(f"Failed to execute daily market rollover: {e}")


scheduler.add_job(
    scheduled_daily_market_rollover,
    'cron',
    hour=17,
    minute=1,
    id="daily_market_day_change_rollover",
    replace_existing=True,
    misfire_grace_time=3600,
)
logger.info("Scheduled Daily Market Day-Change Rollover at 00:01 WIB (17:01 UTC)")


async def scheduled_calendar_live_sync():
    """
    Automated periodic economic calendar sync.
    Runs every 15 minutes to synchronize live TradingView releases into calendar_events.json.
    """
    logger.info("Executing scheduled periodic economic calendar sync from TradingView...")
    try:
        from app.services.trading_council_service import TradingCouncilService
        service = TradingCouncilService()
        result = await service.sync_calendar_events_with_live_data()
        logger.info(f"Periodic calendar sync completed: {result.events_updated} events updated, {result.news_scraped} news items.")
    except Exception as e:
        logger.error(f"Failed to execute scheduled calendar sync: {e}")


scheduler.add_job(
    scheduled_calendar_live_sync,
    'cron',
    minute='*/15',
    id="calendar_live_sync_job",
    replace_existing=True,
    misfire_grace_time=300,
)
logger.info("Scheduled Periodic Economic Calendar Live Sync every 15 minutes (*/15)")


async def scheduled_mindset_community_broadcast():
    """Dispatches AI-generated investor mindset broadcast to General Group on Mon/Wed/Fri at 08:00 WIB."""
    logger.info("Executing scheduled Mon/Wed/Fri Investor Mindset Broadcast (08:00 WIB)...")
    try:
        from app.services.broadcast_service import BroadcastService
        svc = BroadcastService()
        result = await svc.broadcast_multichannel(category="mindset", channels=["whatsapp"])
        logger.info(f"Investor Mindset Broadcast completed: status={result.status}")
    except Exception as e:
        logger.error(f"Failed to execute Investor Mindset Broadcast: {e}")


scheduler.add_job(
    scheduled_mindset_community_broadcast,
    'cron',
    day_of_week='mon,wed,fri',
    hour=1,
    minute=0,
    id="mindset_community_mwf_broadcast",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled Investor Mindset Broadcast (Mon/Wed/Fri 08:00 WIB / 01:00 UTC)")


async def scheduled_sunday_macro_summary_community_broadcast():
    """Dispatches Sunday weekly macroeconomic summary with closing investor quote at 08:00 WIB."""
    logger.info("Executing scheduled Sunday Macroeconomic Summary Broadcast (08:00 WIB)...")
    try:
        from app.services.broadcast_service import BroadcastService
        svc = BroadcastService()
        result = await svc.broadcast_multichannel(category="mindset_macro", channels=["whatsapp"])
        logger.info(f"Sunday Macroeconomic Summary Broadcast completed: status={result.status}")
    except Exception as e:
        logger.error(f"Failed to execute Sunday Macroeconomic Summary Broadcast: {e}")


scheduler.add_job(
    scheduled_sunday_macro_summary_community_broadcast,
    'cron',
    day_of_week='sun',
    hour=1,
    minute=0,
    id="mindset_community_sunday_macro_broadcast",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled Sunday Weekly Macro Summary Broadcast (Sun 08:00 WIB / 01:00 UTC)")


async def scheduled_fast_advisor_telemetry_refresh():
    """Fast 30-minute telemetry sync updating live yields, FX, silver, OHLCV, and news without LLM cost."""
    try:
        from app.services.macro_advisor_service import MacroAdvisorService
        res = await MacroAdvisorService().refresh_telemetry_only()
        logger.debug(
            f"Fast Multi-Asset telemetry sync done: group={res.primary_focus_decision.priority_1_group_decision.chosen_group}, "
            f"pick={res.primary_focus_decision.priority_2_subclass_selection.chosen_asset_class}"
        )
    except Exception as exc:
        logger.warning(f"Failed 30m Multi-Asset telemetry refresh: {exc}")


async def scheduled_daily_macro_advisor_refresh():
    """Strategic 3x/day Hermes Thinking synthesis at Asia open (06:15 WIB), IDX midday (13:15 WIB), and US open (21:15 WIB)."""
    logger.info("Executing Multi-Asset Advisor session synthesis refresh...")
    try:
        from app.services.macro_advisor_service import MacroAdvisorService
        svc = MacroAdvisorService()
        res = await svc.get_advisor_recommendation(force_refresh=True, wait_for_llm=True, use_team=True)
        logger.info(
            f"Multi-Asset Advisor session refresh done: group={res.primary_focus_decision.priority_1_group_decision.chosen_group}, "
            f"pick={res.primary_focus_decision.priority_2_subclass_selection.chosen_asset_class}, engine={res.engine_used}"
        )
    except Exception as exc:
        logger.warning(f"Failed Multi-Asset Advisor session refresh: {exc}")


scheduler.add_job(
    scheduled_fast_advisor_telemetry_refresh,
    'interval',
    minutes=30,
    id="macro_advisor_telemetry_30m",
    replace_existing=True,
    misfire_grace_time=900,
)
scheduler.add_job(
    scheduled_daily_macro_advisor_refresh,
    'cron',
    hour='6,14,23',
    minute=15,
    id="daily_multi_asset_macro_advisor_refresh",
    replace_existing=True,
    misfire_grace_time=36000,
)


async def scheduled_gold_team_refresh():
    """Refresh the Gold Analysis sub-agent team. Does nothing while HERMES_TEAM_ENABLED is false."""
    try:
        from app.services.xau_service import XAUService
        await XAUService().refresh_gold_team()
    except Exception as exc:
        logger.warning(f"Failed gold team refresh: {exc}")


# Cron times are UTC: 06:35, 13:35 and 21:35 WIB, 20 minutes after the advisor so the two teams do not overlap.
scheduler.add_job(
    scheduled_gold_team_refresh,
    'cron',
    hour='6,14,23',
    minute=35,
    id="gold_team_refresh",
    replace_existing=True,
    misfire_grace_time=3600,
)
logger.info("Scheduled Multi-Asset Advisor: 30m live telemetry sync + 3x/day session reasoning (06:15, 13:15, 21:15 WIB)")


async def scheduled_rl_outcome_settlement():
    """Settles due RL prediction tickets against real market prices and triggers Batch Contrastive Critic."""
    try:
        from app.services.rl_calibration_service import RLCalibrationService
        res = await RLCalibrationService.evaluate_due_outcomes_and_run_critic(run_llm_critic=True)
        logger.info(
            f"RL outcome settlement done: settled={res.get('settled_count', 0)}, "
            f"critic_rules={res.get('critic_rules_added', 0)}, retired={res.get('retired_count', 0)}"
        )
    except Exception as exc:
        logger.warning(f"Failed RL outcome settlement cron: {exc}")


scheduler.add_job(
    scheduled_rl_outcome_settlement,
    'cron',
    hour=17,
    minute=30,
    id="daily_rl_outcome_settlement",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled daily RL outcome settlement & Batch Contrastive Critic (17:30 UTC / 00:30 WIB)")


async def scheduled_sector_recap_and_qdrant_sync():
    """Sync weekly/monthly 2021-2027 sector recaps across backend/cache and upsert into Qdrant RAG."""
    try:
        from app.services.sector_recap_service import SectorRecapService
        res = await SectorRecapService.build_and_sync_to_qdrant(backfill_years=True)
        logger.info(
            f"Sector recap & Qdrant RAG sync done: files={res.get('files_written', 0)}, "
            f"qdrant={res.get('qdrant_upserted', 0)}, week={res.get('active_week_key')}"
        )
        return res
    except Exception as exc:
        logger.warning(f"Failed sector recap & Qdrant RAG cron: {exc}")
        return {"status": "error", "error": str(exc)}


scheduler.add_job(
    scheduled_sector_recap_and_qdrant_sync,
    'cron',
    hour=23,
    minute=25,
    id="daily_sector_recap_qdrant_sync",
    replace_existing=True,
    misfire_grace_time=36000,
)
logger.info("Scheduled daily rollover Week/Month Sector Recap -> Qdrant RAG sync (06:25 WIB / 23:25 UTC)")


async def scheduled_market_overview_warmup():
    """Refresh expired global indices, forex, and movers every 6m (30m on weekends) into shared cache."""
    global _last_weekend_overview_ts
    import time
    from app.utils.yahoo_rate_limiter import is_equity_weekend_closed

    if is_equity_weekend_closed():
        now_mono = time.monotonic()
        if _last_weekend_overview_ts > 0 and (now_mono - _last_weekend_overview_ts) < _WEEKEND_POLL_INTERVAL_SECONDS:
            return {"skipped": True, "reason": "weekend_throttle"}
        _last_weekend_overview_ts = now_mono

    try:
        from app.services.market_overview_service import MarketOverviewService
        summary = await MarketOverviewService.warmup_all_overviews(force_refresh=False)
        logger.debug(f"6m MarketOverview warmup done: {summary}")
    except Exception as exc:
        logger.warning(f"Failed 6m MarketOverview warmup: {exc}")


scheduler.add_job(
    scheduled_market_overview_warmup,
    'interval',
    minutes=6,
    id="market_overview_5m_warmup",
    replace_existing=True,
    misfire_grace_time=300,
)
logger.info("Scheduled 6m MarketOverview persistent Redis/SQLite warmup (indices, forex, idx/us/commodities movers)")


async def scheduled_hero_chart_history_refresh():
    """Keep the saved IHSG and S&P 500 history current whenever a provider answers."""
    try:
        from app.services.market_data_service import MarketDataService
        summary = await MarketDataService.refresh_hero_history()
        log = logger.warning if summary["failed"] else logger.debug
        log(f"Hero chart history refresh: {summary}")
    except Exception as exc:
        logger.warning(f"Failed hero chart history refresh: {exc}")


scheduler.add_job(
    scheduled_hero_chart_history_refresh,
    'interval',
    minutes=30,
    id="hero_chart_history_refresh",
    replace_existing=True,
    misfire_grace_time=300,
)


async def scheduled_morning_news_trading_broadcast():
    """Dispatches simple morning News Trading brief to BROADCAST_CHAT_ID_ANNOUNCEMENTS on Mon-Fri at 07:30 WIB."""
    from datetime import datetime, timedelta, timezone
    from app.utils.redis import get_redis_client

    wib_now = datetime.now(timezone(timedelta(hours=7)))
    wib_today = wib_now.strftime("%Y-%m-%d")
    if wib_now.weekday() > 4:
        logger.info(f"Skipping Morning News Trading Broadcast on weekend ({wib_today}).")
        return {"dispatched": False, "reason": "weekend"}

    redis_key = f"broadcast:news_trading_sent:{wib_today}"
    r = None
    try:
        r = await get_redis_client()
        if r and await r.get(redis_key):
            logger.info(f"Morning News Trading Broadcast already sent today ({wib_today}). Skipping.")
            return {"dispatched": False, "reason": "already_sent_today"}
    except Exception as exc:
        logger.debug(f"News trading idempotency read skipped: {exc}")

    logger.info("Executing scheduled Mon-Fri Morning News Trading Broadcast (07:30 WIB)...")
    try:
        from app.services.broadcast_service import BroadcastService

        svc = BroadcastService()
        result = await svc.broadcast_multichannel(category="news_trading", channels=["whatsapp"])
        delivered = bool(getattr(result, "status", "") in ("success", "partial_success"))
        if delivered and r:
            try:
                await r.set(redis_key, "1", ex=172800)
            except Exception as exc:
                logger.debug(f"News trading idempotency write skipped: {exc}")
        logger.info(f"Morning News Trading Broadcast completed: status={result.status}")
        return {"dispatched": delivered, "status": result.status, "date_wib": wib_today}
    except Exception as e:
        logger.error(f"Failed to execute Morning News Trading Broadcast: {e}")
        return {"dispatched": False, "reason": str(e)}


scheduler.add_job(
    scheduled_morning_news_trading_broadcast,
    'cron',
    day_of_week='mon-fri',
    hour=0,
    minute=30,
    id="morning_news_trading_mon_fri_broadcast",
    replace_existing=True,
    misfire_grace_time=3600,
)
logger.info(
    "Scheduled Mon-Fri Morning News Trading Broadcast + Mon/Wed/Fri post-Commodity Promo -> BROADCAST_CHAT_ID_ANNOUNCEMENTS (07:30 WIB / 00:30 UTC)"
)


async def scheduled_market_digest(market: str, now: datetime | None = None):
    """Send the daily digest to one Intel AI group, at most once per weekday."""
    from app.services import market_digest_service
    from app.services.broadcast_service import BroadcastService
    from app.utils.redis import get_redis_client

    wib_now = now or datetime.now(timezone(timedelta(hours=7)))
    if wib_now.weekday() > 4:
        return {"dispatched": False, "reason": "weekend"}

    redis_key = f"broadcast:digest_{market}_sent:{wib_now:%Y-%m-%d}"
    redis_conn = None
    claimed = False
    try:
        redis_conn = await get_redis_client()
        if redis_conn and await redis_conn.get(redis_key):
            return {"dispatched": False, "reason": "already_sent_today"}

        text = await market_digest_service.build_market_digest(market, wib_now)
        if not text:
            logger.info(f"{market.upper()} digest skipped: no important news")
            return {"dispatched": False, "reason": "no_important_news"}

        # Claimed before sending so two workers cannot both send it.
        if redis_conn:
            claimed = bool(await redis_conn.set(redis_key, "1", ex=172800, nx=True))
            if not claimed:
                return {"dispatched": False, "reason": "already_sent_today"}

        result = await BroadcastService().broadcast_multichannel(
            category=market, channels=["whatsapp"], message=text, title=f"{market.upper()} daily digest"
        )
        delivered = result.status in ("success", "partial_success")
        if claimed and not delivered:
            await redis_conn.delete(redis_key)
        logger.info(f"{market.upper()} digest finished: status={result.status}")
        return {"dispatched": delivered, "status": result.status}
    except Exception as exc:
        logger.error(f"Failed to send {market.upper()} digest: {exc}")
        return {"dispatched": False, "reason": str(exc)}


# Cron hours are UTC: IDX at 08:15 WIB, US at 20:00 WIB.
for _market, _hour, _minute in (("idx", 1, 15), ("us", 13, 0)):
    scheduler.add_job(
        scheduled_market_digest,
        'cron',
        args=[_market],
        day_of_week='mon-fri',
        hour=_hour,
        minute=_minute,
        id=f"{_market}_daily_digest",
        replace_existing=True,
        misfire_grace_time=3600,
    )
