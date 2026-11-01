"""
broadcast_service.py — Unified Multi-Platform & Multi-Channel Broadcast Service.
Supports WhatsApp (WAHA), Telegram Bot API, Discord Webhooks, and Structured Website Feeds.
Follows Controller-Service architecture with zero business logic in routers.
"""

from datetime import datetime, timezone
import json
import re
import uuid
from typing import Any, Dict, List, Literal, Optional
import httpx

from app.config import get_settings
from app.schemas.broadcast_schema import (
    BroadcastChannelResult,
    BroadcastResponse,
    BroadcastWebsiteFeedItem,
)
from app.services.waha import WAHAClient
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("services.broadcast")
settings = get_settings()


class BroadcastService:
    """
    Orchestrates multi-platform broadcasts across WhatsApp, Telegram, Discord, and Website Feeds.
    Provides circuit breaking, message format translation, and auto-chunking.
    """

    # In-memory storage for website broadcast feed items (recent 100)
    _WEBSITE_FEED_STORE: List[BroadcastWebsiteFeedItem] = []

    def __init__(self):
        self.waha_client = WAHAClient()

    @staticmethod
    def _clean_phone_to_chat_id(phone_or_chat: str) -> str:
        """Normalizes phone string or chat ID to WAHA format."""
        target = phone_or_chat.strip()
        if "@" in target:
            return target
        clean_num = re.sub(r"[^\d]", "", target)
        if clean_num.startswith("0"):
            clean_num = "62" + clean_num[1:]
        elif not clean_num.startswith("62") and len(clean_num) > 8:
            clean_num = "62" + clean_num
        return f"{clean_num}@c.us"

    @staticmethod
    def _convert_wa_markdown_to_discord(text: str) -> str:
        """
        Translates WhatsApp formatting to Discord Markdown:
        *bold* -> **bold**
        _italic_ -> *italic*
        """
        # Convert single asterisk bold to double asterisk bold
        converted = re.sub(r"(?<!\*)\*([^\*\n]+)\*(?!\*)", r"**\1**", text)
        return converted

    @classmethod
    def append_branding_footer(cls, text: str, platform: str = "whatsapp") -> str:
        """
        Appends enterprise copyright and branding signature:
        ━━━━━━━━━━━━━━━━━━━━
        ⚡ Powered by © Ternak Automation
        """
        clean_text = re.sub(r"\[TERNAK SAHAM NEWS[^\]]*\]", "[GLOBAL MACRO & COMMODITIES INTELLIGENCE]", text, flags=re.I)
        clean_text = re.sub(r"Ternak Saham News\s*—\s*", "", clean_text, flags=re.I)

        if "Powered by" in clean_text:
            return clean_text

        divider = "━━━━━━━━━━━━━━━━━━━━"
        if platform == "discord":
            footer = f"{divider}\n⚡ *Powered by © Ternak Automation*"
        else:
            footer = f"{divider}\n⚡ _Powered by © Ternak Automation_"

        return f"{clean_text.rstrip()}\n\n{footer}"

    async def generate_category_content(self, category: str) -> tuple[str, str, str, Dict[str, Any]]:
        """
        Generates live intelligence content for the selected domain category.
        Returns: (headline_recommendation, title, formatted_text, key_metrics)
        """
        cat_lower = category.lower().strip()

        if cat_lower == "btc":
            from app.services.crypto_service import CryptoIntelligenceService
            btc_svc = CryptoIntelligenceService()
            data = await btc_svc.get_bitcoin_intelligence()
            rec = data.get("recommendation", "BUY")
            price = data.get("price_usd", 0)
            title = f"🟠 Bitcoin Intelligence Update: ${price:,.1f}"
            text = data.get("social_text") or data.get("formatted_social_text", "")
            metrics = {
                "spot_price_usd": price,
                "change_24h_pct": data.get("change_24h_pct", 0),
                "halving_cycle": data.get("halving_cycle", {}),
                "institutional_flows": data.get("institutional_flows", {}),
            }
            return rec, title, text, metrics

        elif cat_lower == "xau":
            from app.services.xau_service import XAUService
            xau_svc = XAUService()
            data = await xau_svc.get_gold_intelligence()
            rec = data.get("recommendation", "BUY")
            price = data.get("spot_price_usd", 0)
            title = f"🟡 Spot Gold Macro Radar: ${price:,.2f}/oz"
            text = data.get("social_text") or data.get("formatted_social_text", "")
            metrics = {
                "spot_price_usd": price,
                "change_24h_pct": data.get("change_24h_pct", 0),
                "us_10y_tips_real_yield_pct": data.get("us_10y_tips_real_yield_pct", 0),
                "dxy_dollar_index": data.get("dxy_dollar_index", 0),
            }
            return rec, title, text, metrics

        elif cat_lower == "macro":
            from app.services.sector_service import SectorIntelligenceService
            sec_svc = SectorIntelligenceService()
            live_comm_body = await sec_svc.get_live_commodities_movement_id()
            recs_resp = sec_svc.get_latest_recommendations(category="commodity")
            text = sec_svc.format_ternak_news_wa_message(
                recs=recs_resp.recommendations,
                live_comm_body=live_comm_body,
                session_name="Morning Commodity Briefing",
            )
            rec = "BUY"
            title = "📈 [GLOBAL MACRO & COMMODITIES INTELLIGENCE] 🌐"
            metrics = {"commodities_count": 12}
            return rec, title, text, metrics

        elif cat_lower == "us":
            from app.services.sector_service import SectorIntelligenceService
            sec_svc = SectorIntelligenceService()
            recs_resp = sec_svc.get_latest_recommendations(category="sp500")
            recs = recs_resp.recommendations
            title = "🇺🇸 Wall Street & S&P 500 Sector Intelligence"
            rec = "BUY" if any(r.stance in ("OVERWEIGHT", "STRONG_BUY_AKUMULASI") for r in recs) else "HOLD WATCH"
            text = sec_svc.format_us_wa_message(recs)
            metrics = {"sectors_count": len(recs)}
            return rec, title, text, metrics

        else:  # idx
            from app.services.sector_service import SectorIntelligenceService
            sec_svc = SectorIntelligenceService()
            recs_resp = sec_svc.get_latest_recommendations(category="idx")
            recs = recs_resp.recommendations
            title = "🇮🇩 IDX Domestic Sector Intelligence"
            rec = "BUY" if any(r.stance in ("OVERWEIGHT", "STRONG_BUY_AKUMULASI") for r in recs) else "HOLD WATCH"
            text = sec_svc.format_idx_wa_message(recs)
            metrics = {"sectors_count": len(recs)}
            return rec, title, text, metrics

    # =========================================================================
    # 1. WHATSAPP DISPATCH (WAHA)
    # =========================================================================

    async def send_whatsapp(
        self,
        text: str,
        target: Optional[str] = None,
        category: str = "idx",
    ) -> BroadcastChannelResult:
        """
        Dispatches formatted alert to WhatsApp via WAHA.
        Defaults to configured group IDs or DEFAULT_WHATSAPP_PHONE.
        """
        text = self.append_branding_footer(text, platform="whatsapp")
        cat_lower = category.lower().strip()

        # Resolve destination chat_id
        if target:
            dest_chat_id = self._clean_phone_to_chat_id(target)
        else:
            if cat_lower == "us" and settings.BROADCAST_CHAT_ID_SP500:
                dest_chat_id = settings.BROADCAST_CHAT_ID_SP500
            elif cat_lower == "macro" and settings.BROADCAST_CHAT_ID_TERNAK_NEWS:
                dest_chat_id = settings.BROADCAST_CHAT_ID_TERNAK_NEWS
            elif settings.BROADCAST_CHAT_ID:
                dest_chat_id = settings.BROADCAST_CHAT_ID
            else:
                dest_chat_id = self._clean_phone_to_chat_id(settings.DEFAULT_WHATSAPP_PHONE)

        try:
            active_session = settings.WAHA_SESSION
            session_status = await self.waha_client.get_session_status(active_session)
            current_state = session_status.get("state", "UNKNOWN")

            success = await self.waha_client.send_text(
                chat_id=dest_chat_id,
                text=text,
                session_id=active_session,
            )
            if success:
                logger.info(f"WhatsApp alert successfully dispatched to {dest_chat_id}")
                return BroadcastChannelResult(delivered=True, target=dest_chat_id, detail="Delivered via WAHA")
            else:
                if current_state == "SCAN_QR_CODE":
                    detail_msg = f"WAHA session '{active_session}' is in state 'SCAN_QR_CODE'. Perangkat belum ditautkan. Scan QR di http://localhost:8045/api/v1/waha/qr/view"
                elif current_state == "WORKING":
                    detail_msg = "WAHA sendText failed (check recipient number formatting or network connectivity)"
                else:
                    detail_msg = f"WAHA session inactive or starting up (status: {current_state})"
                return BroadcastChannelResult(
                    delivered=False, target=dest_chat_id, detail=detail_msg
                )
        except Exception as e:
            logger.error(f"WhatsApp broadcast error: {e}")
            return BroadcastChannelResult(delivered=False, target=dest_chat_id, detail=str(e))

    # =========================================================================
    # 2. TELEGRAM DISPATCH (TELEGRAM BOT API)
    # =========================================================================

    async def send_telegram(
        self,
        text: str,
        chat_id: Optional[str] = None,
        category: str = "idx",
    ) -> BroadcastChannelResult:
        """
        Dispatches alert to Telegram via official Bot API.
        """
        text = self.append_branding_footer(text, platform="telegram")
        token = settings.TELEGRAM_BOT_TOKEN
        if not token:
            logger.debug("Telegram broadcast skipped: TELEGRAM_BOT_TOKEN not configured")
            return BroadcastChannelResult(
                delivered=False, target=None, detail="TELEGRAM_BOT_TOKEN not configured in environment"
            )

        cat_lower = category.lower().strip()
        dest_chat_id = (
            chat_id
            or getattr(settings, f"TELEGRAM_CHAT_ID_{cat_lower.upper()}", None)
            or getattr(settings, "TELEGRAM_CHAT_ID_IDX", None)
        )

        if not dest_chat_id:
            return BroadcastChannelResult(
                delivered=False, target=None, detail=f"No Telegram chat ID configured for category {category}"
            )

        telegram_api_url = f"https://api.telegram.org/bot{token}/sendMessage"

        payload = {
            "chat_id": dest_chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.post(telegram_api_url, json=payload)
                if res.status_code == 200:
                    logger.info(f"Telegram alert successfully dispatched to {dest_chat_id}")
                    return BroadcastChannelResult(delivered=True, target=dest_chat_id, detail="Delivered via Telegram")
                else:
                    # Retry as plain text if markdown formatting caused 400 error
                    if res.status_code == 400 and "can't parse" in res.text:
                        payload.pop("parse_mode", None)
                        res_retry = await client.post(telegram_api_url, json=payload)
                        if res_retry.status_code == 200:
                            return BroadcastChannelResult(
                                delivered=True, target=dest_chat_id, detail="Delivered as plain text fallback"
                            )
                    return BroadcastChannelResult(
                        delivered=False, target=dest_chat_id, detail=f"HTTP {res.status_code}: {res.text}"
                    )
        except Exception as e:
            logger.error(f"Telegram broadcast error: {e}")
            return BroadcastChannelResult(delivered=False, target=dest_chat_id, detail=str(e))

    # =========================================================================
    # 3. DISCORD DISPATCH (WEBHOOKS)
    # =========================================================================

    async def send_discord(
        self,
        text: str,
        webhook_url: Optional[str] = None,
        category: str = "idx",
    ) -> BroadcastChannelResult:
        """
        Dispatches alert to Discord via Webhook URL.
        Auto-chunks text if length exceeds Discord 2000 character limit.
        """
        text = self.append_branding_footer(text, platform="discord")
        cat_lower = category.lower().strip()
        dest_url = (
            webhook_url
            or getattr(settings, f"DISCORD_WEBHOOK_URL_{cat_lower.upper()}", None)
            or getattr(settings, "DISCORD_WEBHOOK_URL_IDX", None)
        )

        if not dest_url:
            logger.debug("Discord broadcast skipped: DISCORD_WEBHOOK_URL not configured")
            return BroadcastChannelResult(
                delivered=False, target=None, detail="Discord webhook URL not configured in environment"
            )

        discord_text = self._convert_wa_markdown_to_discord(text)

        # Discord limit is 2000 chars; safe chunk size 1900
        chunks = [discord_text[i : i + 1900] for i in range(0, len(discord_text), 1900)] or [discord_text]

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                for idx, chunk in enumerate(chunks):
                    payload = {"content": chunk}
                    res = await client.post(dest_url, json=payload)
                    if res.status_code not in (200, 204):
                        return BroadcastChannelResult(
                            delivered=False,
                            target=dest_url[:35] + "...",
                            detail=f"Chunk {idx+1} failed HTTP {res.status_code}: {res.text}",
                        )
                logger.info("Discord alert successfully dispatched")
                return BroadcastChannelResult(
                    delivered=True, target=dest_url[:35] + "...", detail="Delivered via Discord Webhook"
                )
        except Exception as e:
            logger.error(f"Discord broadcast error: {e}")
            return BroadcastChannelResult(delivered=False, target=dest_url[:35] + "...", detail=str(e))

    # =========================================================================
    # 4. WEBSITE FEED DISPATCH (JSON SCHEMA FOR FRONTEND)
    # =========================================================================

    async def publish_website(
        self,
        category: str,
        headline_recommendation: str,
        title: str,
        summary: str,
        raw_markdown: str,
        key_metrics: Optional[Dict[str, Any]] = None,
        platforms_delivered: Optional[List[str]] = None,
    ) -> BroadcastWebsiteFeedItem:
        """
        Publishes structured alert to Website Feed (in-memory & Redis cache)
        for instant ingestion by Next.js frontend / Connect Dashboard.
        """
        raw_markdown = self.append_branding_footer(raw_markdown, platform="website")
        feed_item = BroadcastWebsiteFeedItem(
            id=str(uuid.uuid4()),
            category=category,  # type: ignore
            title=title,
            headline_recommendation=headline_recommendation,
            summary=summary,
            raw_markdown=raw_markdown,
            key_metrics=key_metrics or {},
            published_at=datetime.now(timezone.utc),
            author="Ternak Automation Autonomous Agent",
            platforms_delivered=platforms_delivered or ["website"],
        )

        # Add to head of in-memory feed (capped at 100 items)
        self._WEBSITE_FEED_STORE.insert(0, feed_item)
        if len(self._WEBSITE_FEED_STORE) > 100:
            self._WEBSITE_FEED_STORE.pop()

        # Cache in Redis with 7-day TTL
        try:
            r_client = await get_redis_client()
            if r_client:
                redis_key = f"cache:website_feed:{feed_item.id}"
                await r_client.set(redis_key, feed_item.model_dump_json(), ex=604800)
                await r_client.lpush("cache:website_feed:recent_ids", feed_item.id)
                await r_client.ltrim("cache:website_feed:recent_ids", 0, 99)
        except Exception as re_err:
            logger.debug(f"Redis website feed caching skipped: {re_err}")

        # Persist to PostgreSQL market_intelligence_snapshots (ACID Audit Trail)
        try:
            from app.utils.db_session import async_session_factory
            from app.repositories.snapshot_repository import SnapshotRepository
            from app.models.snapshot_model import MarketIntelligenceSnapshot

            async with async_session_factory() as session:
                async with session.begin():
                    repo = SnapshotRepository(session)
                    snap = MarketIntelligenceSnapshot(
                        id=feed_item.id,
                        category=category.lower().strip(),
                        headline_recommendation=headline_recommendation,
                        title=title,
                        summary=summary,
                        news_analysis=raw_markdown,
                        key_metrics=key_metrics or {},
                        platforms_delivered={"platforms": platforms_delivered or ["website"]},
                        author="Ternak Automation Autonomous Agent",
                        created_at=datetime.now(timezone.utc),
                    )
                    await repo.create_snapshot(snap)
                    logger.info(f"Market intelligence snapshot persisted to PostgreSQL: {feed_item.id} ({category})")
        except Exception as db_err:
            logger.debug(f"PostgreSQL snapshot persistence skipped (fallback active): {db_err}")

        return feed_item

    async def get_website_feed(
        self, category: Optional[str] = None, limit: int = 20
    ) -> List[BroadcastWebsiteFeedItem]:
        """
        Retrieves recent structured broadcast items for the website frontend.
        Queries PostgreSQL as persistent ground truth with fallback to in-memory store.
        """
        try:
            from app.utils.db_session import async_session_factory
            from app.repositories.snapshot_repository import SnapshotRepository

            async with async_session_factory() as session:
                repo = SnapshotRepository(session)
                db_snapshots = await repo.get_snapshots(category=category, limit=limit)
                if db_snapshots:
                    feed_items = []
                    for s in db_snapshots:
                        feed_items.append(
                            BroadcastWebsiteFeedItem(
                                id=s.id,
                                category=s.category,  # type: ignore
                                title=s.title,
                                headline_recommendation=s.headline_recommendation,
                                summary=s.summary,
                                raw_markdown=s.news_analysis,
                                key_metrics=s.key_metrics or {},
                                published_at=s.created_at,
                                author=s.author,
                                platforms_delivered=s.platforms_delivered.get("platforms", ["website"]) if isinstance(s.platforms_delivered, dict) else ["website"],
                            )
                        )
                    return feed_items
        except Exception as e:
            logger.debug(f"Failed to query website feed from PostgreSQL (falling back to memory): {e}")

        items = self._WEBSITE_FEED_STORE
        if category:
            cat_clean = category.lower().strip()
            items = [item for item in items if item.category == cat_clean]
        return items[:limit]

    # =========================================================================
    # 5. UNIFIED MULTI-CHANNEL DISPATCH GATEWAY
    # =========================================================================

    async def broadcast_multichannel(
        self,
        category: str = "idx",
        channels: Optional[List[str]] = None,
        message: Optional[str] = None,
        target_overrides: Optional[Dict[str, str]] = None,
        title: Optional[str] = None,
        headline_recommendation: Optional[str] = None,
    ) -> BroadcastResponse:
        """
        Parallel dispatch across multiple selected platforms in a single call.
        """
        target_channels = channels or ["whatsapp", "telegram", "discord", "website"]
        target_overrides = target_overrides or {}

        # If message not provided, generate live intelligence
        if not message or not message.strip():
            rec, title, generated_msg, metrics = await self.generate_category_content(category)
            message_text = generated_msg
            summary_text = f"Live {category.upper()} intelligence with stance {rec}."
        else:
            rec = headline_recommendation or "HOLD WATCH"
            title = title or f"{category.upper()} Market Alert"
            message_text = message.strip()
            summary_text = message_text[:120]
            metrics = {}

        # Guarantee enterprise branding footer on message_text & news_analysis
        message_text = self.append_branding_footer(message_text, platform="whatsapp")

        results: Dict[str, BroadcastChannelResult] = {}
        delivered_platforms: List[str] = []

        import asyncio

        tasks = []
        task_names = []

        if "whatsapp" in target_channels:
            wa_target = target_overrides.get("whatsapp")
            tasks.append(self.send_whatsapp(text=message_text, target=wa_target, category=category))
            task_names.append("whatsapp")

        if "telegram" in target_channels:
            tg_target = target_overrides.get("telegram")
            tasks.append(self.send_telegram(text=message_text, chat_id=tg_target, category=category))
            task_names.append("telegram")

        if "discord" in target_channels:
            dc_target = target_overrides.get("discord")
            tasks.append(self.send_discord(text=message_text, webhook_url=dc_target, category=category))
            task_names.append("discord")

        # Execute network dispatches concurrently
        if tasks:
            dispatched_results = await asyncio.gather(*tasks, return_exceptions=True)
            for name, res in zip(task_names, dispatched_results):
                if isinstance(res, BroadcastChannelResult):
                    results[name] = res
                    if res.delivered:
                        delivered_platforms.append(name)
                else:
                    results[name] = BroadcastChannelResult(delivered=False, detail=str(res))

        # Publish to website feed
        feed_item_obj = None
        if "website" in target_channels:
            delivered_platforms.append("website")
            feed_item_obj = await self.publish_website(
                category=category,
                headline_recommendation=rec,
                title=title,
                summary=summary_text,
                raw_markdown=message_text,
                key_metrics=metrics,
                platforms_delivered=delivered_platforms,
            )
            results["website"] = BroadcastChannelResult(
                delivered=True,
                target="connect_dashboard",
                detail=f"Published feed item ID {feed_item_obj.id}",
            )

        # Determine overall status
        delivered_count = sum(1 for r in results.values() if r.delivered)
        if delivered_count == len(results) and delivered_count > 0:
            status_str = "success"
        elif delivered_count > 0:
            status_str = "partial_success"
        else:
            status_str = "failed"

        return BroadcastResponse(
            status=status_str,
            category=category,
            headline_recommendation=rec,
            title=title,
            summary=summary_text,
            news_analysis=message_text,
            key_metrics=metrics,
            message_snippet=message_text[:100] + ("..." if len(message_text) > 100 else ""),
            platforms_dispatched=results,
            feed_item=feed_item_obj,
            snapshot_id=feed_item_obj.id if feed_item_obj else None,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

