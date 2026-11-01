from app.agents.state import AgentState
from app.config import get_settings
from app.repositories.event_repository import EventRepository
from app.services.idx_universe import is_official_idx_ticker
from app.services.sector_mapping import is_valid_single_stock_ticker, GLOBAL_SOURCES, SP500_TAXONOMY
from app.utils.db_session import async_session_factory
from app.utils.hash import generate_event_hash, clean_canonical_url, normalize_title
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client


logger = get_logger("agents.ingestion")
settings = get_settings()


async def ingestion_node(state: AgentState) -> dict:
    """
    Ingestion & Deduplication Node (Multi-Layer):
    1. Rejects non-stock pseudo-tickers and commodities immediately.
    2. Enforces BEI ticker universe membership for domestic feeds.
    3. Checks Redis fast in-memory sliding window cache (URL & title).
    4. Computes normalized, timestamp-drift-free SHA-256 event_hash.
    5. Validates against PostgreSQL (canonical URL & content hash).
    """
    doc = state["document"]

    # Strict Ticker Gatekeeper
    if not is_valid_single_stock_ticker(doc.ticker):
        logger.warning(
            f"Non-stock/macro ticker rejected in ingestion node: '{doc.ticker}' - {doc.title}"
        )
        return {
            "event_hash": "REJECTED_NON_STOCK",
            "is_duplicate": True,
        }

    # Domestic vs Global Check: Domestic feeds require official BEI ticker membership
    us_tickers = {t for info in SP500_TAXONOMY.values() for t in info.get("tickers", [])}
    src = str(getattr(doc, "source_name", "") or "").upper()
    is_global = (
        src in GLOBAL_SOURCES
        or any(x in src.lower() for x in ["us", "sec", "cnbc_global", "global", "nasdaq", "nyse", "yahoo_finance", "tradingview", "marketwatch"])
        or doc.ticker.upper() in us_tickers
    )
    is_domestic = not is_global

    if is_domestic and not is_official_idx_ticker(doc.ticker):
        logger.warning(
            f"Non-official BEI ticker rejected in domestic ingestion: '{doc.ticker}' - {doc.title}"
        )
        return {
            "event_hash": "REJECTED_NON_STOCK",
            "is_duplicate": True,
        }

    clean_url = clean_canonical_url(doc.source_url)
    clean_t = normalize_title(doc.title)
    event_hash = generate_event_hash(
        ticker=doc.ticker,
        event_type="PENDING_CLASSIFICATION",
        publication_date=doc.publication_date,
        title=doc.title,
        source_url=doc.source_url,
    )

    is_dup = False
    redis_conn = await get_redis_client()

    # Lapis 1: Redis Fast In-Memory Deduplication & 24h Ticker Cooldown (AI Token Saver)
    if redis_conn:
        try:
            if await redis_conn.get(f"ticker_wa_sent_24h:{doc.ticker.upper()}"):
                logger.info(
                    f"🛑 [24H TICKER COOLDOWN] Ticker '{doc.ticker}' already alerted to WhatsApp in last 24h. Skipping LLM pipeline to save AI tokens.",
                    ticker=doc.ticker,
                    title=doc.title,
                )
                is_dup = True
            if not is_dup and clean_url:
                if await redis_conn.get(f"dedup:url:{doc.ticker.upper()}:{clean_url}"):
                    is_dup = True
            if not is_dup and clean_t:
                if await redis_conn.get(f"dedup:title:{doc.ticker.upper()}:{clean_t}"):
                    is_dup = True
        except Exception as e:
            logger.debug(f"Redis dedup check skipped: {e}")

    # Lapis 2 & 3: PostgreSQL Database Check
    if not is_dup:
        try:
            async with async_session_factory() as session:
                repo = EventRepository(session)
                is_dup = await repo.is_duplicate_event(
                    ticker=doc.ticker,
                    title=doc.title,
                    source_url=doc.source_url,
                    event_hash=event_hash,
                )
        except Exception as e:
            logger.warning(f"Failed to connect to DB for deduplication check: {e}")

    # Record in Redis if unique
    if not is_dup and redis_conn:
        try:
            if clean_url:
                await redis_conn.set(f"dedup:url:{doc.ticker.upper()}:{clean_url}", "1", ex=172800)
            if clean_t:
                await redis_conn.set(f"dedup:title:{doc.ticker.upper()}:{clean_t}", "1", ex=172800)
        except Exception:
            pass


    if is_dup:
        logger.info(
            "Duplicate event detected during ingestion",
            ticker=doc.ticker,
            event_hash=event_hash,
            title=doc.title,
            source_url=clean_url,
        )

    emiten_dossier = None
    if not is_dup:
        try:
            if is_domestic:
                from app.services.ihsg_service import IHSGDossierService
                emiten_svc = IHSGDossierService()
                emiten_dossier = await emiten_svc.get_formatted_dossier_prompt(doc.ticker)
            else:
                from app.services.us_stock_service import USStockService
                us_svc = USStockService()
                emiten_dossier = await us_svc.get_formatted_dossier_prompt(doc.ticker)

            if emiten_dossier:
                logger.info(f"Retrieved official entity dossier for ${doc.ticker.upper()} in < 1ms")
        except Exception as e:
            logger.debug(f"Failed to fetch entity dossier for {doc.ticker}: {e}")

    return {
        "event_hash": event_hash,
        "is_duplicate": is_dup,
        "emiten_dossier": emiten_dossier,
    }

