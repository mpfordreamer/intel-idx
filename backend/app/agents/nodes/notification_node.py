from datetime import datetime, timezone, timedelta
import httpx
from app.agents.state import AgentState
from app.config import get_settings
from app.repositories.alert_log_repository import AlertLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.waha_schema import WAHASendTextRequest
from app.utils.hash import clean_canonical_url, normalize_title
from app.utils.redis import get_redis_client

from app.services.sector_mapping import (
    GLOBAL_SOURCES,
    SP500_TAXONOMY,
    is_pure_us_alert,
    is_indonesian_market_content,
)
from app.utils.db_session import async_session_factory
from app.utils.errors import is_token_or_quota_error
from app.utils.logger import get_logger

logger = get_logger("agents.notification")
settings = get_settings()

# WITA Timezone (Waktu Indonesia Tengah / UTC+8) for Daily Calendar Reset
WITA_TZ = timezone(timedelta(hours=8))
MAX_DAILY_HOLD_WATCH = 3
MAX_DAILY_AVOID = 3

_MEMORY_HOLD_WATCH_COUNTS: dict[str, int] = {}
_MEMORY_AVOID_COUNTS: dict[str, int] = {}


async def notification_node(state: AgentState) -> dict:
    """
    Notification Node:
    Queries subscribers for the ticker from PostgreSQL,
    sends formatted WA message via WAHA HTTP API (/api/sendText),
    and records outbound attempts in AlertLog.
    Enforces daily quota for HOLD_WATCH (max 3/day) and AVOID (max 3/day) per market (US/IDX) in WITA.
    """
    doc = state["document"]
    wa_msg = state.get("wa_formatted_message", "")
    event_id = state.get("saved_event_id")

    if not wa_msg or not wa_msg.strip() or is_token_or_quota_error(wa_msg):
        logger.warning(
            "🛑 [TOKEN HABIS / OUTBOUND SUPPRESSED] Alert dibatalkan dari WhatsApp karena pesan kosong atau terindikasi token/kuota habis.",
            ticker=doc.ticker,
        )
        return {"notified_subscribers_count": 0}

    subscribers: list[str] = []
    try:
        async with async_session_factory() as session:
            user_repo = UserRepository(session)
            subscribers = await user_repo.get_subscribers_by_ticker(doc.ticker)
    except Exception as e:
        logger.warning(f"Failed to fetch subscribers from DB: {e}")

    # Determine broadcast channel: US channel for US equities, IDX channel for BEI
    us_tickers = {t for info in SP500_TAXONOMY.values() for t in info.get("tickers", [])}
    is_us = (
        doc.source_name in GLOBAL_SOURCES
        or doc.source_name in ("YAHOO_FINANCE", "YAHOO_FINANCE_US")
        or doc.ticker.upper() in us_tickers
    )

    if is_us:
        extracted = state.get("extracted_data")
        if is_pure_us_alert(ticker=doc.ticker, title=doc.title, raw_text=doc.raw_text or "", extracted_data=extracted):
            broadcast_target = settings.BROADCAST_CHAT_ID_SP500 or settings.BROADCAST_CHAT_ID
        elif is_indonesian_market_content(title=doc.title, text=doc.raw_text or ""):
            logger.warning(
                "🛑 [US BROADCAST ROUTED TO IDX] Terdeteksi entitas/emiten Indonesia pada berita bursa AS. Dialihkan ke grup IDX.",
                ticker=doc.ticker,
                title=doc.title,
            )
            broadcast_target = settings.BROADCAST_CHAT_ID
        else:
            logger.warning(
                "🛑 [BROADCAST SUPPRESSED] Berita bursa global non-US / asing. Pengiriman notifikasi dibatalkan.",
                ticker=doc.ticker,
                title=doc.title,
            )
            return {"notified_subscribers_count": 0}
    else:
        broadcast_target = settings.BROADCAST_CHAT_ID

    if broadcast_target and broadcast_target not in subscribers:
        subscribers.append(broadcast_target)

    if not subscribers:
        logger.info("No active subscribers or broadcast chat for ticker", ticker=doc.ticker)
        return {"notified_subscribers_count": 0}

    # Lapis 4: Alert Cooldown Gatekeeper (Prevent duplicate dispatches within 60 mins & 24h per ticker)
    clean_url = clean_canonical_url(doc.source_url)
    clean_t = normalize_title(doc.title)
    cooldown_key = (
        f"alert_cooldown:{doc.ticker.upper()}:{clean_url}"
        if clean_url
        else f"alert_cooldown:{doc.ticker.upper()}:{clean_t}"
    )
    ticker_cooldown_key = f"ticker_wa_sent_24h:{doc.ticker.upper()}"

    redis_conn = await get_redis_client()
    if redis_conn:
        try:
            if await redis_conn.get(ticker_cooldown_key):
                logger.warning(
                    "🛑 [24H TICKER SUPPRESSED] Duplicate outbound alert suppressed by 24-hour ticker window",
                    ticker=doc.ticker,
                    title=doc.title,
                )
                return {"notified_subscribers_count": 0}

            if await redis_conn.get(cooldown_key):
                logger.warning(
                    "🛑 [COOLDOWN SUPPRESSED] Duplicate outbound alert suppressed by 60-minute cooldown window",
                    ticker=doc.ticker,
                    title=doc.title,
                    url=clean_url,
                )
                return {"notified_subscribers_count": 0}
        except Exception as e:
            logger.debug(f"Redis alert cooldown check skipped: {e}")

    # Determine market classification for quota gating (US vs IDX)
    pure_us = is_us and is_pure_us_alert(
        ticker=doc.ticker,
        title=doc.title,
        raw_text=doc.raw_text or "",
        extracted_data=state.get("extracted_data"),
    )
    market_tag = "us" if pure_us else "idx"
    today_date = datetime.now(WITA_TZ).strftime("%Y-%m-%d")

    rec_class = (state.get("recommendation_class") or "").upper().strip()

    # Lapis 5: Daily HOLD_WATCH Quota Gatekeeper (Max 3 alerts per calendar day for US & IDX in WITA)
    is_hold_watch = any(h in rec_class for h in ("HOLD", "WAIT"))
    if is_hold_watch:
        daily_hold_key = f"daily_hold_watch_count:{market_tag}:{today_date}"
        hold_count = 0
        if redis_conn:
            try:
                hold_count = await redis_conn.incr(daily_hold_key)
                if hold_count == 1:
                    await redis_conn.expire(daily_hold_key, 172800)
            except Exception as e:
                logger.debug(f"Redis daily hold watch check skipped: {e}")

        if hold_count == 0:
            _MEMORY_HOLD_WATCH_COUNTS[daily_hold_key] = _MEMORY_HOLD_WATCH_COUNTS.get(daily_hold_key, 0) + 1
            hold_count = _MEMORY_HOLD_WATCH_COUNTS[daily_hold_key]

        if hold_count > MAX_DAILY_HOLD_WATCH:
            logger.warning(
                f"🛑 [DAILY HOLD_WATCH CAP EXCEEDED] Kuota harian HOLD_WATCH (max {MAX_DAILY_HOLD_WATCH}/hari WITA) untuk {market_tag.upper()} telah tercapai (count={hold_count}, tanggal={today_date} WITA). Outbound notifikasi dibatalkan.",
                ticker=doc.ticker,
                title=doc.title,
                market=market_tag,
                count=hold_count,
                limit=MAX_DAILY_HOLD_WATCH,
                date_wita=today_date,
            )
            return {"notified_subscribers_count": 0}

    # Lapis 6: Daily AVOID Quota Gatekeeper (Max 3 alerts per calendar day for US & IDX in WITA)
    is_avoid = "AVOID" in rec_class
    if is_avoid:
        daily_avoid_key = f"daily_avoid_count:{market_tag}:{today_date}"
        avoid_count = 0
        if redis_conn:
            try:
                avoid_count = await redis_conn.incr(daily_avoid_key)
                if avoid_count == 1:
                    await redis_conn.expire(daily_avoid_key, 172800)
            except Exception as e:
                logger.debug(f"Redis daily avoid check skipped: {e}")

        if avoid_count == 0:
            _MEMORY_AVOID_COUNTS[daily_avoid_key] = _MEMORY_AVOID_COUNTS.get(daily_avoid_key, 0) + 1
            avoid_count = _MEMORY_AVOID_COUNTS[daily_avoid_key]

        if avoid_count > MAX_DAILY_AVOID:
            logger.warning(
                f"🛑 [DAILY AVOID CAP EXCEEDED] Kuota harian AVOID (max {MAX_DAILY_AVOID}/hari WITA) untuk {market_tag.upper()} telah tercapai (count={avoid_count}, tanggal={today_date} WITA). Outbound notifikasi dibatalkan.",
                ticker=doc.ticker,
                title=doc.title,
                market=market_tag,
                count=avoid_count,
                limit=MAX_DAILY_AVOID,
                date_wita=today_date,
            )
            return {"notified_subscribers_count": 0}

    sent_count = 0
    async with httpx.AsyncClient(timeout=10.0) as http_client:
        for phone in subscribers:
            chat_id = phone if "@" in phone else f"{phone}@c.us"
            payload = WAHASendTextRequest(
                chatId=chat_id,
                text=wa_msg,
                session=settings.WAHA_SESSION,
            )

            status = "PENDING"
            err_msg = None

            headers = {}
            if settings.WAHA_API_KEY:
                headers["X-Api-Key"] = settings.WAHA_API_KEY

            try:
                resp = await http_client.post(
                    f"{settings.WAHA_API_URL}/api/sendText",
                    json=payload.model_dump(),
                    headers=headers,
                )
                if resp.status_code in {200, 201}:
                    status = "SENT"
                    sent_count += 1
                else:
                    status = "FAILED"
                    err_msg = f"HTTP {resp.status_code}: {resp.text}"
            except Exception as e:
                status = "FAILED"
                err_msg = str(e)
                logger.error("Failed to send WAHA alert", phone=phone, error=str(e))

            # Record AlertLog in PostgreSQL
            try:
                async with async_session_factory() as session:
                    log_repo = AlertLogRepository(session)
                    await log_repo.log_attempt(
                        phone_number=phone,
                        message_content=wa_msg,
                        status=status,
                        event_id=event_id,
                        error_message=err_msg,
                    )
                    await session.commit()
            except Exception as db_err:
                logger.error("Failed to save AlertLog", error=str(db_err))

    # Multi-Channel Distribution Fan-Out (Telegram, Discord, Website Live Stream)
    try:
        from app.services.broadcast_service import BroadcastService
        broadcast_service = BroadcastService()
        cat_for_broadcast = "us" if is_us else "idx"
        await broadcast_service.broadcast_multichannel(
            category=cat_for_broadcast,
            channels=["telegram", "discord", "website"],
            message=wa_msg,
            title=doc.title,
            headline_recommendation=state.get("recommendation_class", "UNKNOWN"),
        )
    except Exception as multi_err:
        logger.debug(f"Multi-channel fan-out error: {multi_err}")

    # Record 60-minute URL cooldown and 24-hour (1-day) ticker cooldown if dispatched successfully
    if sent_count > 0 and redis_conn:
        try:
            await redis_conn.set(cooldown_key, "1", ex=3600)
            await redis_conn.set(ticker_cooldown_key, "1", ex=86400)
        except Exception:
            pass

    logger.info(
        "Notification node completed",
        ticker=doc.ticker,
        sent_count=sent_count,
        total_subscribers=len(subscribers),
    )

    return {"notified_subscribers_count": sent_count}


async def get_daily_quota_stats() -> dict:
    """
    Returns current daily HOLD_WATCH and AVOID alert quotas and counts for US and IDX under WITA calendar (UTC+8).
    """
    today_date = datetime.now(WITA_TZ).strftime("%Y-%m-%d")
    stats = {
        "timezone": "WITA (UTC+8)",
        "today_date": today_date,
        "hold_watch": {
            "max_quota_per_market": MAX_DAILY_HOLD_WATCH,
            "counts": {"us": 0, "idx": 0},
        },
        "avoid": {
            "max_quota_per_market": MAX_DAILY_AVOID,
            "counts": {"us": 0, "idx": 0},
        },
        # Backward-compatible legacy keys
        "max_quota_per_market": MAX_DAILY_HOLD_WATCH,
        "counts": {"us": 0, "idx": 0},
    }
    redis_conn = await get_redis_client()
    for tag in ("us", "idx"):
        # HOLD_WATCH
        hk = f"daily_hold_watch_count:{tag}:{today_date}"
        h_cnt = 0
        if redis_conn:
            try:
                val = await redis_conn.get(hk)
                if val:
                    h_cnt = int(val)
            except Exception:
                pass
        if h_cnt == 0 and hk in _MEMORY_HOLD_WATCH_COUNTS:
            h_cnt = _MEMORY_HOLD_WATCH_COUNTS[hk]
        stats["hold_watch"]["counts"][tag] = h_cnt
        stats["counts"][tag] = h_cnt

        # AVOID
        ak = f"daily_avoid_count:{tag}:{today_date}"
        a_cnt = 0
        if redis_conn:
            try:
                val = await redis_conn.get(ak)
                if val:
                    a_cnt = int(val)
            except Exception:
                pass
        if a_cnt == 0 and ak in _MEMORY_AVOID_COUNTS:
            a_cnt = _MEMORY_AVOID_COUNTS[ak]
        stats["avoid"]["counts"][tag] = a_cnt

    return stats


async def get_daily_hold_watch_stats() -> dict:
    """
    Legacy wrapper for backward compatibility.
    """
    return await get_daily_quota_stats()
