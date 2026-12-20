"""
broadcast_service.py — Unified Multi-Platform & Multi-Channel Broadcast Service.
Supports WhatsApp (WAHA), Telegram Bot API, Discord Webhooks, and Structured Website Feeds.
Follows Controller-Service architecture with zero business logic in routers.
"""

from datetime import datetime, timedelta, timezone
import asyncio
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

    # 0. DYNAMIC MULTICHANNEL ROUTING REGISTRY PERSISTENCE & RESOLUTION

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
                "whatsapp": [settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS] if settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS else [],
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
            "mindset": {
                "whatsapp": [getattr(settings, "BROADCAST_CHAT_ID_MINDSET", None)] if getattr(settings, "BROADCAST_CHAT_ID_MINDSET", None) else [],
                "telegram": [],
                "discord": [],
            },
            "announcements": {
                "whatsapp": [settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS] if settings.BROADCAST_CHAT_ID_ANNOUNCEMENTS else [],
                "telegram": [],
                "discord": [],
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
            "mindset_macro": "announcements",
            "macro_summary": "announcements",
            "app_promo": "announcements",
            "promo": "announcements",
            "news_trading": "announcements",
            "gold_news_trade": "announcements",
            "simple_news_trading": "announcements",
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
            elif canonical_cat == "mindset":
                val = getattr(settings, "BROADCAST_CHAT_ID_MINDSET", None)
                return [val] if val else []
            elif canonical_cat == "us":
                val = getattr(settings, "BROADCAST_CHAT_ID_SP500", None)
                return [val] if val else []
            elif canonical_cat in ("macro", "announcements"):
                val = getattr(settings, "BROADCAST_CHAT_ID_ANNOUNCEMENTS", None)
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
        clean_text = re.sub(r"\bTernak Saham\b", "Ternak Investasi", clean_text, flags=re.I)

        if "Ternak Automation" in clean_text:
            return clean_text

        divider = "━━━━━━━━━━━━━━━━━━━━"
        disclaimer = "_Disclaimer: Analisis berbasis data bursa & kecerdasan buatan. Bukan ajakan transaksi mengikat. Do Your Own Research (DYOR)._"
        if platform == "discord":
            footer = f"{divider}\n⚡ *Powered by © Ternak Automation*\n\n{disclaimer}"
        else:
            footer = f"{divider}\n⚡ _Powered by © Ternak Automation_\n\n{disclaimer}"

        return f"{clean_text.rstrip()}\n\n{footer}"

    @staticmethod
    def _resolve_public_promo_url() -> str:
        """Return public domain URL for community broadcasts, never leaking localhost."""
        raw = str(getattr(settings, "APP_PUBLIC_URL", "") or "").strip().rstrip("/")
        lowered = raw.lower()
        if not raw or "localhost" in lowered or "127.0.0.1" in lowered or "0.0.0.0" in lowered:
            return "https://alteraimarket.com"
        return raw

    @staticmethod
    async def _load_macro_broadcast_snapshot() -> tuple[str, str, Dict[str, Any], Dict[str, Any]]:
        """Load cached IDX & US macro subagent telemetry once for community broadcasts."""
        from app.services.hermes_service import HermesService

        hermes = HermesService()
        idx_res, us_res = await asyncio.gather(
            hermes.get_indonesian_macro_subagent(force_refresh=False),
            hermes.get_us_macro_subagent(force_refresh=False),
            return_exceptions=True,
        )

        idx_data = idx_res if isinstance(idx_res, dict) else {}
        us_data = us_res if isinstance(us_res, dict) else {}
        idx_stance = str(idx_data.get("stance_badge") or "UNKNOWN").upper()
        us_stance = str(us_data.get("stance_badge") or "UNKNOWN").upper()

        market_snapshot: Dict[str, Any] = {
            "idx": {
                "stance": idx_stance,
                "composite_score": idx_data.get("composite_macro_score"),
                "direction": idx_data.get("ihsg_direction"),
                "index_summary": idx_data.get("market_index_summary"),
                "summary": idx_data.get("summary_conclusion"),
                "leading_sectors": idx_data.get("leading_sectors", []),
                "risk_factors": idx_data.get("risk_factors", []),
                "variables": [
                    {
                        "name": v.get("variable_name"),
                        "value": v.get("raw_display"),
                        "previous": v.get("previous_display"),
                        "delta": v.get("delta_display"),
                        "status": v.get("health_status"),
                    }
                    for v in (idx_data.get("evaluated_variables") or [])
                    if isinstance(v, dict)
                ],
            },
            "us": {
                "stance": us_stance,
                "composite_score": us_data.get("composite_macro_score"),
                "direction": us_data.get("wall_street_direction"),
                "index_summary": us_data.get("market_index_summary"),
                "summary": us_data.get("summary_conclusion"),
                "risk_factors": us_data.get("risk_factors", []),
            },
        }
        return idx_stance, us_stance, idx_data, market_snapshot

    @staticmethod
    async def _invoke_clean_wa_broadcast(
        system_prompt: str,
        human_prompt: str,
        *,
        max_tokens: int = 1200,
        temperature: float = 0.55,
    ) -> str:
        """Invoke LLM for community broadcast and enforce WhatsApp style & safety hygiene."""
        from langchain_core.messages import HumanMessage, SystemMessage
        from app.services.llm_factory import LLMFactory

        ai_body = await LLMFactory.invoke_for_broadcast(
            messages=[
                SystemMessage(content=system_prompt),
                HumanMessage(content=human_prompt),
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        cleaned_body = (ai_body or "").strip()
        if not cleaned_body:
            raise RuntimeError("AI returned empty broadcast content.")

        cleaned_body = re.sub(r"\*\*([^\*\n]+)\*\*", r"*\1*", cleaned_body)
        cleaned_body = re.sub(r"\bSaudaraku\s+([Ii]nvestor)\b", r"Sobat \1", cleaned_body)
        cleaned_body = re.sub(r"\bSaudaraku\b,?\s*", "Sobat Investor, ", cleaned_body)
        cleaned_body = re.sub(r"\bHalo\s+(?:PARA\s+)?Investor\b", "Halo Sobat Investor", cleaned_body, flags=re.I)
        cleaned_body = re.sub(r"\bTernak\s+Saham\b", "Ternak Investasi", cleaned_body, flags=re.I)
        cleaned_body = cleaned_body.replace("—", "-")
        return cleaned_body

    async def _generate_ai_mindset_broadcast(
        self, mode: Literal["mindset", "mindset_macro"] = "mindset"
    ) -> tuple[str, str, str, Dict[str, Any]]:
        """
        Generates authentic Indonesian investor mindset or Sunday weekly macro summary
        from cached IDX and US macro subagent outputs with zero hardcoded fallback copy.
        """
        idx_stance, us_stance, idx_data, market_snapshot = await self._load_macro_broadcast_snapshot()

        if mode == "mindset_macro":
            system_prompt = (
                "Kamu adalah mentor investasi pasar modal Indonesia untuk grup komunitas investor ritel Ternak Investasi Community. "
                "Tulis rangkuman makroekonomi mingguan dalam Bahasa Indonesia yang alami, hangat, jujur terhadap data, "
                "dan mudah dipahami pemula.\n"
                "Aturan mutlak format:\n"
                "1. Baris pertama WAJIB judul tebal WhatsApp murni (*Judul Singkat*) tanpa kata 'Tema Hari Ini'. Gunakan satu tanda bintang (*tebal*) untuk penekanan, JANGAN gunakan dua bintang (**tebal**).\n"
                "2. Sapa pembaca secara profesional menggunakan kata 'Halo Sobat Investor' (dilarang keras menggunakan sapaan 'Saudaraku', 'Saudara', atau 'Halo Investor' tanpa kata 'Sobat').\n"
                "3. Jelaskan kondisi makroekonomi Indonesia dan global/AS apa adanya sesuai data pasar aktual.\n"
                "4. WAJIB tulis seluruh angka, persentase, nilai mata uang, suku bunga, inflasi, dan indeks memakai digit angka langsung (misal: 5,47%, 3,36 miliar dolar, 6%, Rp 18.407, -2,92%, 5.213). DILARANG keras mengeja angka menjadi kata huruf (seperti 'lima koma empat tujuh').\n"
                "5. Dilarang memakai tanda kurung (), dilarang menyebut angka persen alokasi portofolio, dan hindari jargon teknis AI.\n"
                "6. Di bagian paling akhir pesan, sertakan tepat 1 kutipan tokoh investasi/ekonomi yang maknanya BERKAITAN LANGSUNG dengan kesimpulan atau situasi makro yang baru saja dibahas pada pesan ini, format: _\"Kutipan...\"_ - Nama Tokoh."
            )
            human_prompt = (
                "Buat broadcast rangkuman makroekonomi mingguan beserta 1 kutipan di bagian bawah yang berkaitan langsung dengan kondisi makro pada ringkasan tersebut "
                f"berdasarkan data aktual berikut:\n{json.dumps(market_snapshot, ensure_ascii=False)}"
            )
            header = "🌍 *[RANGKUMAN MAKROEKONOMI MINGGUAN | TERNAK INVESTASI COMMUNITY]*"
            title = "🌍 Rangkuman Makroekonomi Mingguan"
            token_budget = 1800
        else:
            system_prompt = (
                "Kamu adalah mentor psikologi investasi dan strategi pasar untuk komunitas umum Ternak Investasi Community. "
                "Tulis pesan mindset investor dalam Bahasa Indonesia yang natural, membumi, dan relevan dengan situasi pasar saat ini "
                "(apakah sedang BULLISH, SIDEWAYS, atau BEARISH).\n"
                "Aturan mutlak format:\n"
                "1. Baris pertama WAJIB judul tebal WhatsApp murni (*Judul Singkat*) tanpa kata 'Tema Hari Ini'. Gunakan satu tanda bintang (*tebal*), JANGAN gunakan dua bintang (**tebal**).\n"
                "2. Sapa pembaca menggunakan kata 'Halo Sobat Investor' saja (dilarang keras menggunakan kata 'Saudaraku' atau 'Saudara').\n"
                "3. Kaitkan refleksi mindset dengan kondisi pasar aktual secara jujur tanpa melebih-lebihkan.\n"
                "4. WAJIB tulis seluruh angka dan persentase memakai digit angka langsung (misal: 5,47%, Rp 18.407), DILARANG mengeja angka menjadi kata huruf.\n"
                "5. Dilarang memakai tanda kurung (), dilarang menyebut angka persen alokasi portofolio, dan dilarang memakai kata klise pemasaran AI."
            )
            compact_snapshot = {
                k: v
                for k, v in market_snapshot.items()
                if v is not None and v != "" and v != [] and v != {}
            }
            human_prompt = (
                "Tulis pesan mindset investor hari ini untuk grup komunitas sesuai kondisi pasar aktual berikut:\n"
                f"{json.dumps(compact_snapshot, ensure_ascii=False, separators=(',', ':'))}"
            )
            header = "💡 *[MINDSET INVESTOR | TERNAK INVESTASI COMMUNITY]*"
            title = "💡 Mindset Investor Ternak Investasi Community"
            token_budget = 1100

        cleaned_body = await self._invoke_clean_wa_broadcast(
            system_prompt,
            human_prompt,
            max_tokens=min(token_budget, 1200),
        )
        text = f"{header}\n\n{cleaned_body}"
        metrics = {
            "mode": mode,
            "idx_stance": idx_stance,
            "us_stance": us_stance,
            "idx_score": idx_data.get("composite_macro_score"),
        }
        return idx_stance, title, text, metrics

    @staticmethod
    def _fmt_num_id(value: float, decimals: int = 2) -> str:
        """Format number in Indonesian dot-thousands / comma-decimal notation."""
        formatted = f"{value:,.{decimals}f}"
        return formatted.replace(",", "_").replace(".", ",").replace("_", ".")

    @staticmethod
    def _fmt_signed_pct_id(value: Any) -> str:
        """Format optional percentage delta cleanly as ' (+2,28%)' or '' when unavailable."""
        if value is None:
            return ""
        try:
            num = float(value)
        except (TypeError, ValueError):
            return ""
        sign = "+" if num > 0 else ("-" if num < 0 else "")
        return f" ({sign}{abs(num):.2f}%)".replace(".", ",")

    async def _load_promo_numeric_lines(
        self,
        market_snapshot: Dict[str, Any],
    ) -> tuple[List[str], Dict[str, Any]]:
        """Load verified live numeric market bullets (IHSG, SPX, XAU, BTC, USD/IDR) with zero dummy data."""
        quotes: Dict[str, Any] = {}
        try:
            from app.repositories.realtime_quote_repository import RealtimeQuoteRepository
            from app.utils.db_session import async_session_factory

            async with async_session_factory() as session:
                quotes = await RealtimeQuoteRepository(session).get_by_tickers(
                    ["IHSG", "SPX", "XAU", "BTC"]
                )
        except Exception as exc:
            logger.debug(f"Promo numeric DB lookup skipped: {exc}")

        lines: List[str] = []
        numeric_snapshot: Dict[str, Any] = {}

        for ticker, label, prefix, decimals in (
            ("IHSG", "IHSG", "", 2),
            ("SPX", "S&P 500", "", 2),
            ("XAU", "XAU", "$", 2),
        ):
            row = quotes.get(ticker)
            raw_price = getattr(row, "price", None) if row is not None else None
            if raw_price is None:
                continue
            try:
                price = float(raw_price)
            except (TypeError, ValueError):
                continue
            if price <= 0:
                continue
            chg = getattr(row, "change_pct", None)
            pct_str = self._fmt_signed_pct_id(chg)
            lines.append(f"• {label}: {prefix}{self._fmt_num_id(price, decimals)}{pct_str}")
            numeric_snapshot[ticker] = {"price": price, "change_pct": float(chg) if chg is not None else None}

        # BTC sanity guard: avoid stale previous_close mismatch (e.g., non-live row with >25% swing)
        btc_price: Optional[float] = None
        btc_chg: Optional[float] = None
        btc_row = quotes.get("BTC")
        if btc_row is not None and getattr(btc_row, "price", None) is not None:
            try:
                cand_price = float(btc_row.price)
                cand_chg = float(btc_row.change_pct) if btc_row.change_pct is not None else None
                cand_src = str(getattr(btc_row, "source", "") or "")
                is_suspicious = cand_src != "yahoo_v8_live" and cand_chg is not None and abs(cand_chg) > 25.0
                if cand_price > 0 and not is_suspicious:
                    btc_price, btc_chg = cand_price, cand_chg
            except (TypeError, ValueError):
                pass

        if btc_price is None:
            try:
                from app.services.crypto_service import CryptoIntelligenceService

                btc_data = await CryptoIntelligenceService().get_bitcoin_intelligence()
                if isinstance(btc_data, dict):
                    raw_btc = btc_data.get("price_usd")
                    if raw_btc is not None and float(raw_btc) > 0:
                        btc_price = float(raw_btc)
                        raw_btc_chg = btc_data.get("change_24h_pct")
                        btc_chg = float(raw_btc_chg) if raw_btc_chg is not None else None
            except Exception as exc:
                logger.debug(f"Promo BTC fallback lookup skipped: {exc}")

        if btc_price is not None and btc_price > 0:
            lines.append(f"• BTC: ${self._fmt_num_id(btc_price, 0)}{self._fmt_signed_pct_id(btc_chg)}")
            numeric_snapshot["BTC"] = {"price": btc_price, "change_pct": btc_chg}

        # USD/IDR directly from already-loaded Indonesian macro variables (zero extra I/O)
        for var in (market_snapshot.get("idx", {}).get("variables") or []):
            if not isinstance(var, dict):
                continue
            v_name = str(var.get("name") or "").lower()
            if "kurs" not in v_name and "rupiah" not in v_name:
                continue
            raw_val = str(var.get("value") or "")
            rp_match = re.search(r"Rp\s*[\d.,]+", raw_val)
            if not rp_match:
                continue
            pct_match = re.search(r"([+-]?\d+(?:[.,]\d+)?)\s*%", raw_val)
            pct_part = f" ({pct_match.group(1).replace('.', ',')}%)".replace("  ", " ") if pct_match else ""
            fx_display = f"{rp_match.group(0).strip()}{pct_part}"
            lines.append(f"• USD/IDR: {fx_display}")
            numeric_snapshot["USD_IDR"] = fx_display
            break

        return lines, numeric_snapshot

    async def _generate_app_promo_broadcast(self) -> tuple[str, str, str, Dict[str, Any]]:
        """Generates simple, numeric-backed AlterAI Market ID promo broadcast after Commodity Briefing."""
        idx_stance, us_stance, idx_data, market_snapshot = await self._load_macro_broadcast_snapshot()
        numeric_lines, numeric_snapshot = await self._load_promo_numeric_lines(market_snapshot)
        public_url = self._resolve_public_promo_url()
        wib_now = datetime.now(timezone(timedelta(hours=7)))
        weekday = wib_now.weekday()
        iso_week = wib_now.isocalendar().week

        promo_variants = (
            {
                "headline": "*Pantau Pergerakan IHSG, Wall Street, XAU, Crypto dan Komoditas*",
                "intro": "Halo Sobat Investor, cek ringkasan pasar pagi ini:",
                "cta": f"👉 Buka grafik, Top Gainers & Losers, dan AI di {public_url}",
            },
            {
                "headline": "*Ringkasan Angka Pasar Lintas Aset Hari Ini*",
                "intro": "Halo Sobat Investor, ini angka terbaru jelang aktivitas pasar:",
                "cta": f"👉 Cek Gold News Trade dan Desktop App Windows/Mac di {public_url}",
            },
            {
                "headline": "*Snapshot Pasar Global & Domestik*",
                "intro": "Halo Sobat Investor, pantau cepat posisi pasar saat ini:",
                "cta": f"👉 Lihat detail sektor dan tanya AlterAI Market di {public_url}",
            },
        )
        slot_by_weekday = {0: 0, 2: 1, 4: 2}
        slot_idx = slot_by_weekday.get(weekday, (weekday + iso_week) % 3)
        if weekday in (0, 2, 4) and iso_week % 2 == 0:
            slot_idx = (slot_idx + 1) % 3
        chosen = promo_variants[slot_idx]

        data_block = f"\n\n" + "\n".join(numeric_lines) if numeric_lines else ""
        header = "📢 *[ALTERAI MARKET ID]*"
        title = "📢 Pantau Pasar di AlterAI Market ID"
        text = f"{header}\n\n{chosen['headline']}\n\n{chosen['intro']}{data_block}\n\n{chosen['cta']}"
        metrics = {
            "mode": "app_promo",
            "angle_slot": slot_idx,
            "public_url": public_url,
            "idx_stance": idx_stance,
            "us_stance": us_stance,
            "idx_score": idx_data.get("composite_macro_score"),
            "numeric_count": len(numeric_lines),
            "numeric_snapshot": numeric_snapshot,
        }
        return idx_stance, title, text, metrics

    async def _generate_simple_news_trading_broadcast(self) -> tuple[str, str, str, Dict[str, Any]]:
        """Generates simple Monday-Friday morning News Trading guide from live calendar and XAU/DXY."""
        from app.services.trading_council_service import TradingCouncilService
        from app.services.xau_service import XAUService

        wib_now = datetime.now(timezone(timedelta(hours=7)))
        today_wib = wib_now.strftime("%Y-%m-%d")
        weekday_names_id = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
        months_id = (
            "Januari", "Februari", "Maret", "April", "Mei", "Juni",
            "Juli", "Agustus", "September", "Oktober", "November", "Desember",
        )
        today_label = f"{weekday_names_id[wib_now.weekday()]} {wib_now.day} {months_id[wib_now.month - 1]} {wib_now.year}"

        council_svc = TradingCouncilService()
        xau_svc = XAUService()
        cal_res, gold_res = await asyncio.gather(
            council_svc.get_economic_calendar(date_exact=today_wib, impact_min=2, limit=12),
            xau_svc.get_gold_intelligence(),
            return_exceptions=True,
        )

        def _clean_cal_val(raw: Any) -> Optional[str]:
            txt = re.sub(r"^(Konsensus|Sebelumnya)\s*", "", str(raw or "").strip(), flags=re.IGNORECASE).strip()
            if not txt or txt in ("-", "—", "–", "None", "null", "N/A"):
                return None
            return txt

        events_payload: List[Dict[str, Any]] = []
        if not isinstance(cal_res, Exception) and getattr(cal_res, "events", None):
            for ev in cal_res.events:
                title_txt = str(getattr(ev, "title", "") or "").strip()
                if not title_txt:
                    continue
                events_payload.append({
                    "time_wib": str(getattr(ev, "time", "") or "").strip(),
                    "country": str(getattr(ev, "country", "") or "").strip(),
                    "impact": int(getattr(ev, "impact", 2) or 2),
                    "title": title_txt,
                    "previous": _clean_cal_val(getattr(ev, "previous", None)),
                    "forecast": _clean_cal_val(getattr(ev, "forecast", None)),
                })

        gold_data = gold_res if isinstance(gold_res, dict) else {}
        macro_drivers = gold_data.get("macro_drivers") if isinstance(gold_data.get("macro_drivers"), dict) else {}
        gold_snapshot = {
            "xau_usd": gold_data.get("price_usd"),
            "xau_change_24h_pct": gold_data.get("change_24h_pct"),
            "dxy": macro_drivers.get("dxy_dollar_index"),
            "us10y_real_yield_pct": macro_drivers.get("us_10y_tips_real_yield_pct"),
        }
        rec = str(gold_data.get("recommendation") or "HOLD WATCH")
        public_url = self._resolve_public_promo_url()
        gold_trade_url = f"{public_url}/gold-analysis"

        day_tones = (
            "Pembuka Senin: bantu trader membaca agenda berita awal pekan dengan kepala dingin.",
            "Selasa: langsung fokus pada pergerakan harga XAU/DXY dan pemicu data terdekat.",
            "Rabu: tekankan kehati-hatian menghadapi rilis data pertengahan pekan.",
            "Kamis: soroti reaksi cepat pasar AS yang sering berlanjut ke sesi malam WIB.",
            "Penutup Jumat: ingatkan manajemen risiko dan hindari menahan posisi emosional jelang akhir pekan.",
        )
        day_tone = day_tones[min(wib_now.weekday(), 4)]

        snapshot = {
            "date_wib": today_wib,
            "date_label": today_label,
            "market": gold_snapshot,
            "today_events_count": len(events_payload),
            "today_events": events_payload[:6],
        }

        system_prompt = (
            "Kamu adalah mentor trading praktis untuk pemula di AlterAI Market ID. "
            "Tulis ringkasan News Trading Pagi berbahasa Indonesia yang sangat sederhana, mudah dipahami pemula, "
            "jujur terhadap data nyata hari ini, dan alami seperti ditulis langsung oleh mentor setiap pagi Senin sampai Jumat.\n"
            "Aturan mutlak:\n"
            "1. Baris pertama WAJIB judul tebal WhatsApp tunggal *Judul Singkat* pakai satu bintang *tebal*, JANGAN dua bintang **tebal**. Variasikan judul setiap hari secara natural.\n"
            "2. Sapa pembaca memakai 'Halo Sobat Investor,' saja.\n"
            f"3. Nuansa hari ini: {day_tone}\n"
            "4. Gunakan hanya angka nyata dari snapshot (`xau_usd`, `dxy`, dan daftar `today_events`). "
            "Jika sebuah nilai bernilai null, jangan mengarang angka pengganti.\n"
            "5. Jika `today_events_count` > 0: tampilkan jadwal rilis hari ini dalam jam WIB beserta angka Sebelumnya & Konsensus bila ada, "
            "lalu jelaskan dengan bahasa awam aturan sederhana: bila data AS aktual lebih kuat dari konsensus maka Dolar AS cenderung menguat dan Emas tertekan; bila lebih lemah dari konsensus maka Emas berpeluang menguat; plus pengingat tunggu 1 sampai 3 menit setelah rilis agar tidak terjebak spread melebar.\n"
            "6. Jika `today_events_count` == 0: JANGAN mengarang jadwal atau jam rilis apa pun. Sampaikan jujur bahwa kalender berita berdampak tinggi hari ini sedang sepi, jelaskan posisi harga XAU/DXY bila tersedia, dan beri 1 tips praktis menjaga disiplin tanpa memaksakan entry berita.\n"
            "7. Dilarang tanda kurung (), dilarang em dash, dilarang jargon robot, dan dilarang menyebut angka persentase alokasi modal.\n"
            f"8. Tutup dengan ajakan mengecek simulasi Gold News Trade di {gold_trade_url}."
        )
        human_prompt = (
            "Buat pesan News Trading Simple pagi ini berdasarkan data kalender WIB dan harga aktual berikut:\n"
            f"{json.dumps(snapshot, ensure_ascii=False)}"
        )

        cleaned_body = await self._invoke_clean_wa_broadcast(
            system_prompt,
            human_prompt,
            max_tokens=950,
            temperature=0.70,
        )
        if gold_trade_url not in cleaned_body:
            cleaned_body = (
                f"{cleaned_body}\n\n"
                f"👉 Pantau simulasi rilis berita dan sentimen emas di menu Gold News Trade: {gold_trade_url}"
            )

        header = "📰 *[NEWS TRADING HARIAN | ALTERAI MARKET ID]*"
        title = f"📰 News Trading Pagi ({today_label})"
        text = f"{header}\n\n{cleaned_body}"
        metrics = {
            "mode": "news_trading",
            "date_wib": today_wib,
            "events_count": len(events_payload),
            "xau_usd": gold_snapshot.get("xau_usd"),
            "dxy": gold_snapshot.get("dxy"),
        }
        return rec, title, text, metrics

    async def generate_category_content(self, category: str) -> tuple[str, str, str, Dict[str, Any]]:
        """
        Generates live intelligence content for the selected domain category.
        Returns: (headline_recommendation, title, formatted_text, key_metrics)
        """
        cat_lower = category.lower().strip()

        if cat_lower == "mindset":
            return await self._generate_ai_mindset_broadcast(mode="mindset")

        elif cat_lower in ("mindset_macro", "macro_summary"):
            return await self._generate_ai_mindset_broadcast(mode="mindset_macro")

        elif cat_lower in ("announcements", "app_promo", "promo"):
            return await self._generate_app_promo_broadcast()

        elif cat_lower in ("news_trading", "gold_news_trade", "simple_news_trading"):
            return await self._generate_simple_news_trading_broadcast()

        elif cat_lower == "btc":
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

        elif cat_lower in ("commodity", "commodities", "macro_commodity", "macro"):
            from app.services.sector_service import SectorIntelligenceService
            sec_svc = SectorIntelligenceService()
            live_comm_body = await sec_svc.get_live_commodities_movement_id(force_refresh=True)
            recs_resp = sec_svc.get_latest_recommendations(category="commodity")
            session_name = "Morning Commodity Briefing" if cat_lower == "macro" else "Daily Commodity Briefing"
            text = sec_svc.format_ternak_news_wa_message(
                recs=recs_resp.recommendations,
                live_comm_body=live_comm_body,
                session_name=session_name,
            )
            rec = "BUY"
            title = "📈 [GLOBAL MACRO & COMMODITIES INTELLIGENCE] 🌐"
            metrics = {"commodities_count": len(sec_svc._COMMODITY_CATALOG)}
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

    # 1. WHATSAPP DISPATCH (WAHA) — VECTORIZED MULTI-TARGET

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

    # 2. TELEGRAM DISPATCH (TELEGRAM BOT API) — VECTORIZED MULTI-TARGET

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

        from app.utils.http_client import get_http_client
        client = get_http_client()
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

    # 3. DISCORD DISPATCH (WEBHOOKS) — VECTORIZED MULTI-TARGET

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

        from app.utils.http_client import get_http_client
        client = get_http_client()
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

    # 4. WEBSITE FEED DISPATCH (JSON SCHEMA FOR FRONTEND)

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

    # 5. UNIFIED MULTI-CHANNEL DISPATCH GATEWAY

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

