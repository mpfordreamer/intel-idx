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
    _CHANNELS_CONFIG_CACHE: Optional[Dict[str, Dict[str, Any]]] = None

    def __init__(self):
        self.waha_client = WAHAClient()

    # =========================================================================
    # 0. DYNAMIC MULTICHANNEL ROUTING REGISTRY PERSISTENCE & RESOLUTION
    # =========================================================================

    @staticmethod
    def _normalize_targets(val: Any) -> List[str]:
        """Normalizes single string, comma-separated string, or list into clean List[str]."""
        if not val:
            return []
        if isinstance(val, list):
            res = []
            for item in val:
                if isinstance(item, str):
                    for sub in item.split(","):
                        s = sub.strip()
                        if s and s not in res:
                            res.append(s)
            return res
        if isinstance(val, str):
            res = []
            for sub in val.split(","):
                s = sub.strip()
                if s and s not in res:
                    res.append(s)
            return res
        return []

    async def get_active_channels_config(self) -> Dict[str, Dict[str, Any]]:
        """
        Retrieves the active multi-channel routing registry mapping:
        category -> platform -> list of targets.
        Priority:
        1. In-memory cache (_CHANNELS_CONFIG_CACHE)
        2. Redis key 'config:broadcast_channels'
        3. Local file 'backend/cache/broadcast_channels.json'
        4. Environment variable settings.BROADCAST_CHANNELS_CONFIG
        5. Default fallback configuration from environment variables
        """
        if self._CHANNELS_CONFIG_CACHE is not None:
            return self._CHANNELS_CONFIG_CACHE

        # 1. Try Redis
        try:
            r = await get_redis_client()
            if r:
                raw_redis = await r.get("config:broadcast_channels")
                if raw_redis:
                    data = json.loads(raw_redis)
                    if isinstance(data, dict):
                        self._CHANNELS_CONFIG_CACHE = data
                        return data
        except Exception as e:
            logger.debug(f"Failed to read channels config from Redis: {e}")

        # 2. Try Local File
        from pathlib import Path
        cache_file = Path("backend/cache/broadcast_channels.json")
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._CHANNELS_CONFIG_CACHE = data
                    return data
            except Exception as e:
                logger.debug(f"Failed to read broadcast_channels.json: {e}")

        # 3. Try settings.BROADCAST_CHANNELS_CONFIG
        raw_env = getattr(settings, "BROADCAST_CHANNELS_CONFIG", None)
        if raw_env and raw_env.strip():
            try:
                data = json.loads(raw_env.strip())
                if isinstance(data, dict):
                    self._CHANNELS_CONFIG_CACHE = data
                    return data
            except Exception as e:
                logger.warning(f"Failed to parse BROADCAST_CHANNELS_CONFIG from env: {e}")

        # 4. Default Seed Configuration from environment variables
        default_config: Dict[str, Dict[str, Any]] = {
            "idx": {
                "whatsapp": [settings.BROADCAST_CHAT_ID] if settings.BROADCAST_CHAT_ID else [],
                "telegram": [settings.TELEGRAM_CHAT_ID_IDX] if settings.TELEGRAM_CHAT_ID_IDX else [],
                "discord": [settings.DISCORD_WEBHOOK_URL_IDX] if settings.DISCORD_WEBHOOK_URL_IDX else [],
            },
            "us": {
                "whatsapp": [settings.BROADCAST_CHAT_ID_SP500] if settings.BROADCAST_CHAT_ID_SP500 else [],
                "telegram": [settings.TELEGRAM_CHAT_ID_US] if settings.TELEGRAM_CHAT_ID_US else [],
                "discord": [settings.DISCORD_WEBHOOK_URL_US] if settings.DISCORD_WEBHOOK_URL_US else [],
            },
            "macro": {
                "whatsapp": [settings.BROADCAST_CHAT_ID_TERNAK_NEWS] if settings.BROADCAST_CHAT_ID_TERNAK_NEWS else [],
                "telegram": [settings.TELEGRAM_CHAT_ID_MACRO] if settings.TELEGRAM_CHAT_ID_MACRO else [],
                "discord": [settings.DISCORD_WEBHOOK_URL_MACRO] if settings.DISCORD_WEBHOOK_URL_MACRO else [],
            },
            "crypto": {
                "whatsapp": [settings.BROADCAST_CHAT_ID_CRYPTO] if getattr(settings, "BROADCAST_CHAT_ID_CRYPTO", None) else [],
                "telegram": [getattr(settings, "TELEGRAM_CHAT_ID_CRYPTO", None)] if getattr(settings, "TELEGRAM_CHAT_ID_CRYPTO", None) else [],
                "discord": [getattr(settings, "DISCORD_WEBHOOK_URL_CRYPTO", None)] if getattr(settings, "DISCORD_WEBHOOK_URL_CRYPTO", None) else [],
            },
            "xau": {
                "whatsapp": [getattr(settings, "BROADCAST_CHAT_ID_XAU", None)] if getattr(settings, "BROADCAST_CHAT_ID_XAU", None) else [],
                "telegram": [getattr(settings, "TELEGRAM_CHAT_ID_GOLD", None)] if getattr(settings, "TELEGRAM_CHAT_ID_GOLD", None) else [],
                "discord": [getattr(settings, "DISCORD_WEBHOOK_URL_GOLD", None)] if getattr(settings, "DISCORD_WEBHOOK_URL_GOLD", None) else [],
            },
            "commodity": {
                "whatsapp": [getattr(settings, "BROADCAST_CHAT_ID_COMMODITY", None)] if getattr(settings, "BROADCAST_CHAT_ID_COMMODITY", None) else [],
                "telegram": [getattr(settings, "TELEGRAM_CHAT_ID_MACRO", None)] if getattr(settings, "TELEGRAM_CHAT_ID_MACRO", None) else [],
                "discord": [getattr(settings, "DISCORD_WEBHOOK_URL_MACRO", None)] if getattr(settings, "DISCORD_WEBHOOK_URL_MACRO", None) else [],
            },
        }
        self._CHANNELS_CONFIG_CACHE = default_config
        return default_config

    async def save_channels_config(self, new_config: Dict[str, Dict[str, Any]]) -> bool:
        """
        Updates and persists the channels config in-memory, to Redis, and to disk.
        """
        cleaned: Dict[str, Dict[str, Any]] = {}
        for cat, plat_map in new_config.items():
            if not isinstance(plat_map, dict):
                continue
            cat_clean = cat.lower().strip()
            cleaned[cat_clean] = {}
            for plat, val in plat_map.items():
                plat_clean = plat.lower().strip()
                targets = self._normalize_targets(val)
                cleaned[cat_clean][plat_clean] = targets

        self._CHANNELS_CONFIG_CACHE = cleaned

        # Persist to Redis
        try:
            r = await get_redis_client()
            if r:
                await r.set("config:broadcast_channels", json.dumps(cleaned))
        except Exception as e:
            logger.warning(f"Failed to persist channels config to Redis: {e}")

        # Persist to disk
        try:
            from pathlib import Path
            cache_dir = Path("backend/cache")
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache_file = cache_dir / "broadcast_channels.json"
            cache_file.write_text(json.dumps(cleaned, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to persist channels config to disk: {e}")

        logger.info(f"Updated dynamic multichannel routing config: {list(cleaned.keys())}")
        return True

    async def _resolve_targets(
        self,
        platform: str,
        category: str,
        explicit_override: Optional[Any] = None,
    ) -> List[str]:
        """
        Resolves multi-targets for a platform ('whatsapp', 'telegram', 'discord') and category:
        1. If explicit_override is provided, returns normalized explicit_override.
        2. Checks get_active_channels_config().
        3. If not found or empty, checks legacy environment variables.
        4. Category isolation rule: if category is specialized (crypto, xau, commodity, custom)
           and no target is configured, returns [] (safe skip - ZERO leakage).
        """
        if explicit_override:
            normalized = self._normalize_targets(explicit_override)
            if normalized:
                return normalized

        cat_lower = category.lower().strip()
        config = await self.get_active_channels_config()

        alias_map = {
            "btc": "crypto",
            "whale": "crypto",
            "whale_signal": "crypto",
            "screener": "crypto",
            "crypto_screener": "crypto",
            "crypto_signal": "crypto",
            "commodities": "commodity",
            "macro_commodity": "commodity",
            "gold": "xau",
        }
        canonical_cat = alias_map.get(cat_lower, cat_lower)

        # Check in dynamic config
        if canonical_cat in config and platform in config[canonical_cat]:
            targets = self._normalize_targets(config[canonical_cat][platform])
            if targets:
                return targets

        # Fallback to legacy environment variables
        if platform == "whatsapp":
            if canonical_cat == "crypto":
                val = getattr(settings, "BROADCAST_CHAT_ID_CRYPTO", None)
                return [val] if val else []
            elif canonical_cat == "xau":
                val = getattr(settings, "BROADCAST_CHAT_ID_XAU", None)
                return [val] if val else []
            elif canonical_cat == "commodity":
                val = getattr(settings, "BROADCAST_CHAT_ID_COMMODITY", None)
                return [val] if val else []
            elif canonical_cat == "us":
                val = getattr(settings, "BROADCAST_CHAT_ID_SP500", None)
                return [val] if val else []
            elif canonical_cat == "macro":
                val = getattr(settings, "BROADCAST_CHAT_ID_TERNAK_NEWS", None)
                return [val] if val else []
            elif canonical_cat == "idx":
                val = getattr(settings, "BROADCAST_CHAT_ID", None)
                return [val] if val else []
            else:
                return []

        elif platform == "telegram":
            if canonical_cat == "crypto":
                val = getattr(settings, "TELEGRAM_CHAT_ID_CRYPTO", None)
                return [val] if val else []
            elif canonical_cat == "xau":
                val = getattr(settings, "TELEGRAM_CHAT_ID_GOLD", None)
                return [val] if val else []
            elif canonical_cat == "commodity":
                val = getattr(settings, "TELEGRAM_CHAT_ID_MACRO", None)
                return [val] if val else []
            else:
                val = getattr(settings, f"TELEGRAM_CHAT_ID_{canonical_cat.upper()}", None) or (
                    getattr(settings, "TELEGRAM_CHAT_ID_IDX", None) if canonical_cat == "idx" else None
                )
                return [val] if val else []

        elif platform == "discord":
            if canonical_cat == "crypto":
                val = getattr(settings, "DISCORD_WEBHOOK_URL_CRYPTO", None)
                return [val] if val else []
            elif canonical_cat == "xau":
                val = getattr(settings, "DISCORD_WEBHOOK_URL_GOLD", None)
                return [val] if val else []
            elif canonical_cat == "commodity":
                val = getattr(settings, "DISCORD_WEBHOOK_URL_MACRO", None)
                return [val] if val else []
            else:
                val = getattr(settings, f"DISCORD_WEBHOOK_URL_{canonical_cat.upper()}", None) or (
                    getattr(settings, "DISCORD_WEBHOOK_URL_IDX", None) if canonical_cat == "idx" else None
                )
                return [val] if val else []

        return []


    @staticmethod
    def _clean_phone_to_chat_id(phone_or_chat: str) -> str:
        """Normalizes phone string or chat ID to WAHA format, supporting group JIDs (120363*@g.us)."""
        target = str(phone_or_chat or "").split("#")[0].strip()
        if "@" in target:
            if target.startswith("120363") and target.endswith("@c.us"):
                return f"{target[:-5]}@g.us"
            return target
        clean_num = re.sub(r"[^\d]", "", target)
        if clean_num.startswith("120363"):
            return f"{clean_num}@g.us"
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

        if "Ternak Automation" in clean_text:
            return clean_text

        divider = "━━━━━━━━━━━━━━━━━━━━"
        disclaimer = "_Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR)._"
        if platform == "discord":
            footer = f"{divider}\n⚡ *Powered by © Ternak Automation*\n\n{disclaimer}"
        else:
            footer = f"{divider}\n⚡ _Powered by © Ternak Automation_\n\n{disclaimer}"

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

        elif cat_lower in ("crypto_screener", "screener", "whale"):
            from app.services.crypto_screener_service import CryptoScreenerService
            rec, title, text, metrics = CryptoScreenerService.format_crypto_screener_broadcast()
            return rec, title, text, metrics

        elif cat_lower in ("crypto_signal", "signal", "whale_signal"):
            from app.services.crypto_screener_service import CryptoScreenerService, LIVE_SIGNALS_FEED
            latest_signal = LIVE_SIGNALS_FEED[0] if LIVE_SIGNALS_FEED else {}
            rec, title, text, metrics = CryptoScreenerService.format_big_transaction_alert(latest_signal)
            return rec, title, text, metrics

        elif cat_lower in ("commodity", "commodities", "macro_commodity"):
            from app.services.sector_service import SectorIntelligenceService
            sec_svc = SectorIntelligenceService()
            live_comm_body = await sec_svc.get_live_commodities_movement_id()
            recs_resp = sec_svc.get_latest_recommendations(category="commodity")
            text = sec_svc.format_ternak_news_wa_message(
                recs=recs_resp.recommendations,
                live_comm_body=live_comm_body,
                session_name="Daily Commodity Briefing",
            )
            rec = "BUY"
            title = "📈 [GLOBAL MACRO & COMMODITIES INTELLIGENCE] 🌐"
            metrics = {"commodities_count": 12}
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
    # 1. WHATSAPP DISPATCH (WAHA) — VECTORIZED MULTI-TARGET
    # =========================================================================

    async def _send_single_whatsapp(self, dest: str, text: str, active_session: str) -> tuple[str, bool, str]:
        """Dispatches text to a single WhatsApp target via WAHA."""
        chat_id = self._clean_phone_to_chat_id(dest)
        try:
            ok = await self.waha_client.send_text(
                chat_id=chat_id,
                text=text,
                session_id=active_session,
            )
            return chat_id, ok, "Delivered via WAHA" if ok else "WAHA sendText returned false"
        except Exception as e:
            return chat_id, False, str(e)

    async def send_whatsapp(
        self,
        text: str,
        target: Optional[Any] = None,
        category: str = "idx",
    ) -> BroadcastChannelResult:
        """
        Dispatches formatted alert to WhatsApp via WAHA with support for multi-targets.
        """
        text = self.append_branding_footer(text, platform="whatsapp")
        dest_targets = await self._resolve_targets("whatsapp", category, explicit_override=target)
        if not dest_targets:
            msg = f"WhatsApp broadcast skipped: No destination target configured for category '{category}' (strictly isolated)."
            logger.info(msg)
            return BroadcastChannelResult(delivered=False, target=None, detail=msg)

        active_session = settings.WAHA_SESSION
        session_status = await self.waha_client.get_session_status(active_session)
        current_state = session_status.get("state", "UNKNOWN")
        if current_state == "SCAN_QR_CODE":
            detail_msg = f"WAHA session '{active_session}' is in state 'SCAN_QR_CODE'. Perangkat belum ditautkan. Scan QR di /api/v1/waha/qr/view"
            return BroadcastChannelResult(delivered=False, target=", ".join(dest_targets), detail=detail_msg)

        import asyncio
        results = await asyncio.gather(
            *[self._send_single_whatsapp(dest=t, text=text, active_session=active_session) for t in dest_targets],
            return_exceptions=True,
        )

        delivered_targets: List[str] = []
        failed_targets: List[str] = []
        details: List[str] = []

        for item in results:
            if isinstance(item, tuple):
                cid, ok, detail = item
                if ok:
                    delivered_targets.append(cid)
                else:
                    failed_targets.append(cid)
                    details.append(f"{cid}: {detail}")
            elif isinstance(item, Exception):
                details.append(str(item))

        is_delivered = len(delivered_targets) > 0
        summary_detail = (
            f"Delivered to {len(delivered_targets)}/{len(dest_targets)} WhatsApp targets"
            if is_delivered
            else f"Failed all targets: {'; '.join(details)}"
        )
        return BroadcastChannelResult(
            delivered=is_delivered,
            target=", ".join(dest_targets),
            targets_delivered=delivered_targets,
            targets_failed=failed_targets,
            detail=summary_detail,
        )

    # =========================================================================
    # 2. TELEGRAM DISPATCH (TELEGRAM BOT API) — VECTORIZED MULTI-TARGET
    # =========================================================================

    async def _send_single_telegram(self, client: httpx.AsyncClient, token: str, chat_id: str, text: str) -> tuple[str, bool, str]:
        """Dispatches message to a single Telegram chat or channel."""
        telegram_api_url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True,
        }
        try:
            res = await client.post(telegram_api_url, json=payload)
            if res.status_code == 200:
                return chat_id, True, "Delivered via Telegram"
            elif res.status_code == 400 and "can't parse" in res.text:
                payload.pop("parse_mode", None)
                res_retry = await client.post(telegram_api_url, json=payload)
                if res_retry.status_code == 200:
                    return chat_id, True, "Delivered as plain text fallback"
            return chat_id, False, f"HTTP {res.status_code}: {res.text}"
        except Exception as e:
            return chat_id, False, str(e)

    async def send_telegram(
        self,
        text: str,
        chat_id: Optional[Any] = None,
        category: str = "idx",
    ) -> BroadcastChannelResult:
        """
        Dispatches alert to Telegram via official Bot API with support for multi-targets.
        """
        text = self.append_branding_footer(text, platform="telegram")
        token = settings.TELEGRAM_BOT_TOKEN
        if not token:
            logger.debug("Telegram broadcast skipped: TELEGRAM_BOT_TOKEN not configured")
            return BroadcastChannelResult(
                delivered=False, target=None, detail="TELEGRAM_BOT_TOKEN not configured in environment"
            )

        dest_targets = await self._resolve_targets("telegram", category, explicit_override=chat_id)
        if not dest_targets:
            msg = f"Telegram broadcast skipped: No destination chat ID configured for category '{category}'"
            logger.debug(msg)
            return BroadcastChannelResult(delivered=False, target=None, detail=msg)

        import asyncio
        async with httpx.AsyncClient(timeout=10.0) as client:
            results = await asyncio.gather(
                *[self._send_single_telegram(client=client, token=token, chat_id=t, text=text) for t in dest_targets],
                return_exceptions=True,
            )

        delivered_targets: List[str] = []
        failed_targets: List[str] = []
        details: List[str] = []
        for item in results:
            if isinstance(item, tuple):
                cid, ok, detail = item
                if ok:
                    delivered_targets.append(cid)
                else:
                    failed_targets.append(cid)
                    details.append(f"{cid}: {detail}")
            elif isinstance(item, Exception):
                details.append(str(item))

        is_delivered = len(delivered_targets) > 0
        summary_detail = (
            f"Delivered to {len(delivered_targets)}/{len(dest_targets)} Telegram targets"
            if is_delivered
            else f"Failed: {'; '.join(details)}"
        )
        return BroadcastChannelResult(
            delivered=is_delivered,
            target=", ".join(dest_targets),
            targets_delivered=delivered_targets,
            targets_failed=failed_targets,
            detail=summary_detail,
        )

    # =========================================================================
    # 3. DISCORD DISPATCH (WEBHOOKS) — VECTORIZED MULTI-TARGET
    # =========================================================================

    async def _send_single_discord(self, client: httpx.AsyncClient, webhook_url: str, text: str) -> tuple[str, bool, str]:
        """Dispatches message chunks to a single Discord webhook."""
        discord_text = self._convert_wa_markdown_to_discord(text)
        chunks = [discord_text[i : i + 1900] for i in range(0, len(discord_text), 1900)] or [discord_text]
        try:
            for idx, chunk in enumerate(chunks):
                payload = {"content": chunk}
                res = await client.post(webhook_url, json=payload)
                if res.status_code not in (200, 204):
                    return webhook_url[:35], False, f"Chunk {idx+1} failed HTTP {res.status_code}"
            return webhook_url[:35], True, "Delivered via Discord Webhook"
        except Exception as e:
            return webhook_url[:35], False, str(e)

    async def send_discord(
        self,
        text: str,
        webhook_url: Optional[Any] = None,
        category: str = "idx",
    ) -> BroadcastChannelResult:
        """
        Dispatches alert to Discord via Webhook URL with support for multi-targets.
        """
        text = self.append_branding_footer(text, platform="discord")
        dest_targets = await self._resolve_targets("discord", category, explicit_override=webhook_url)
        if not dest_targets:
            msg = f"Discord broadcast skipped: No webhook URL configured for category '{category}'"
            logger.debug(msg)
            return BroadcastChannelResult(delivered=False, target=None, detail=msg)

        import asyncio
        async with httpx.AsyncClient(timeout=10.0) as client:
            results = await asyncio.gather(
                *[self._send_single_discord(client=client, webhook_url=t, text=text) for t in dest_targets],
                return_exceptions=True,
            )

        delivered_targets: List[str] = []
        failed_targets: List[str] = []
        details: List[str] = []
        for item in results:
            if isinstance(item, tuple):
                url_snippet, ok, detail = item
                if ok:
                    delivered_targets.append(url_snippet)
                else:
                    failed_targets.append(url_snippet)
                    details.append(f"{url_snippet}: {detail}")
            elif isinstance(item, Exception):
                details.append(str(item))

        is_delivered = len(delivered_targets) > 0
        summary_detail = (
            f"Delivered to {len(delivered_targets)}/{len(dest_targets)} Discord webhooks"
            if is_delivered
            else f"Failed: {'; '.join(details)}"
        )
        return BroadcastChannelResult(
            delivered=is_delivered,
            target=", ".join(dest_targets),
            targets_delivered=delivered_targets,
            targets_failed=failed_targets,
            detail=summary_detail,
        )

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
        target_overrides: Optional[Dict[str, Any]] = None,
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

