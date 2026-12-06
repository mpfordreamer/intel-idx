"""Multi-layer Anti-Bot IDX Broker Summary Scraper & Optional Authorized Provider Adapter (Zero-Dummy)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import random
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.config import get_settings
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger

logger = get_logger("scrapers.idx_broker")

# Global memory guard: at most 1 headless Chromium instance inside the 1024MB backend container.
_PLAYWRIGHT_SEM: Optional[asyncio.Semaphore] = None


def _get_playwright_sem() -> asyncio.Semaphore:
    global _PLAYWRIGHT_SEM
    if _PLAYWRIGHT_SEM is None:
        _PLAYWRIGHT_SEM = asyncio.Semaphore(1)
    return _PLAYWRIGHT_SEM


_STEALTH_USER_AGENTS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
)

# Public IDX broker group taxonomy (non-secret reference taxonomy)
_FOREIGN_BROKERS = {
    "AK", "BK", "KZ", "ZP", "RX", "CG", "CS", "DP", "DR", "GW",
    "HS", "KK", "ML", "MS", "UB", "YU", "RX", "DB", "FS",
}
_BUMN_BROKERS = {"CC", "NI", "OD", "DX"}


def infer_broker_group(code: str, raw_name: str = "") -> str:
    c = (code or "").upper().strip()
    if c in _BUMN_BROKERS:
        return "BUMN"
    if c in _FOREIGN_BROKERS or any(k in raw_name.lower() for k in ("morgan", "ubs", "credit", "goldman", "nomura", "citigroup", "macquarie", "maybank", "cgs")):
        return "FOREIGN"
    return "LOCAL"


class IDXBrokerScraper:
    """Fetches authentic IDX broker summary via L1 Stealth HTTP, L2 Playwright XHR passive capture, or .env tokens."""

    IDX_BROKER_PAGE = "https://www.idx.co.id/id/data-pasar/ringkasan-perdagangan/ringkasan-broker"
    IDX_BROKER_API = "https://www.idx.co.id/primary/TradingSummary/GetBrokerSummary"
    IDX_STOCK_API = "https://www.idx.co.id/primary/TradingSummary/GetStockSummary"

    @classmethod
    def _build_stealth_headers(cls) -> Dict[str, str]:
        ua = random.choice(_STEALTH_USER_AGENTS)
        return {
            "User-Agent": ua,
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
            "Referer": cls.IDX_BROKER_PAGE,
            "Origin": "https://www.idx.co.id",
            "X-Requested-With": "XMLHttpRequest",
            "Sec-Ch-Ua": '"Chromium";v="126", "Google Chrome";v="126", "Not-A.Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        }

    @classmethod
    def normalize_idx_date(cls, trade_date: Optional[str]) -> Tuple[str, str]:
        """Return (YYYY-MM-DD, YYYYMMDD) normalized date pair."""
        if trade_date:
            cleaned = trade_date.strip()[:10]
            try:
                dt = datetime.strptime(cleaned, "%Y-%m-%d")
                return dt.strftime("%Y-%m-%d"), dt.strftime("%Y%m%d")
            except ValueError:
                pass
        now_dt = datetime.now(timezone.utc)
        return now_dt.strftime("%Y-%m-%d"), now_dt.strftime("%Y%m%d")

    @classmethod
    def parse_idx_broker_json(cls, payload: Any, trade_date_iso: str, source: str) -> List[Dict[str, Any]]:
        """Normalize official IDX GetBrokerSummary JSON list into IDXBrokerSnapshot rows."""
        raw_list = []
        if isinstance(payload, dict):
            raw_list = payload.get("data") or payload.get("replies") or payload.get("Results") or []
        elif isinstance(payload, list):
            raw_list = payload

        rows: List[Dict[str, Any]] = []
        for item in raw_list:
            if not isinstance(item, dict):
                continue
            code = str(item.get("IDFirm") or item.get("Code") or item.get("broker_code") or "").upper().strip()
            if not code:
                continue
            name = str(item.get("FirmName") or item.get("Name") or item.get("broker_name") or "").strip()
            b_val = float(item.get("BuyVal") or item.get("buy_val") or item.get("Value") or 0.0)
            b_vol = float(item.get("BuyVol") or item.get("buy_vol") or item.get("Volume") or 0.0)
            b_freq = int(item.get("BuyFreq") or item.get("buy_freq") or item.get("Frequency") or 0)
            s_val = float(item.get("SellVal") or item.get("sell_val") or 0.0)
            s_vol = float(item.get("SellVol") or item.get("sell_vol") or 0.0)
            s_freq = int(item.get("SellFreq") or item.get("sell_freq") or 0)

            b_lot = round(b_vol / 100.0, 2) if b_vol > 0 else 0.0
            s_lot = round(s_vol / 100.0, 2) if s_vol > 0 else 0.0
            b_avg = round(b_val / b_vol, 2) if b_vol > 0 else 0.0
            s_avg = round(s_val / s_vol, 2) if s_vol > 0 else 0.0

            rows.append({
                "trade_date": trade_date_iso,
                "broker_code": code,
                "broker_name": name,
                "broker_group": infer_broker_group(code, name),
                "symbol": str(item.get("StockCode") or item.get("symbol") or "__MARKET__").upper().strip(),
                "board": "ALL",
                "investor_type": "ALL",
                "buy_val": b_val,
                "buy_lot": b_lot,
                "buy_freq": b_freq,
                "buy_avg": b_avg,
                "sell_val": s_val,
                "sell_lot": s_lot,
                "sell_freq": s_freq,
                "sell_avg": s_avg,
                "net_val": b_val - s_val,
                "net_lot": b_lot - s_lot,
                "source": source,
            })
        return rows

    @classmethod
    async def fetch_with_anti_bot(
        cls,
        trade_date: Optional[str] = None,
        ticker: Optional[str] = None,
        broker_code: Optional[str] = None,
        board: str = "RG",
        investor_type: str = "ALL",
    ) -> Dict[str, Any]:
        """
        Sequential real-data acquisition:
        1. Authorized .env provider (STOCKBIT_BEARER_TOKEN / PTB_API_KEY / GOAPI_KEY) if configured.
        2. Layer 1 Stealth HTTP cookie warmup -> idx.co.id/primary/TradingSummary/GetBrokerSummary.
        3. Layer 2 Headless Playwright Chromium passive XHR capture (guarded by Semaphore(1) + 12s timeout).
        Returns {"status": ..., "rows": [...], "source": ...} with zero fake/dummy rows.
        """
        date_iso, date_idx = cls.normalize_idx_date(trade_date)
        settings = get_settings()

        # Tier 0: Optional user-configured authorized tokens in .env
        if settings.STOCKBIT_BEARER_TOKEN and ticker:
            sb_res = await cls._fetch_stockbit_authorized(
                token=settings.STOCKBIT_BEARER_TOKEN,
                ticker=ticker,
                date_iso=date_iso,
                board=board,
                investor_type=investor_type,
            )
            if sb_res["rows"]:
                return sb_res

        if settings.GOAPI_KEY and ticker:
            go_res = await cls._fetch_goapi_idx(
                api_key=settings.GOAPI_KEY,
                ticker=ticker,
                date_iso=date_iso,
            )
            if go_res["rows"]:
                return go_res

        # Layer 1: Public Delayed IDX Official JSON with Stealth HTTP Session Warmup
        try:
            headers = cls._build_stealth_headers()
            async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=8.0) as sess:
                await sess.get(cls.IDX_BROKER_PAGE, timeout=5.0)
                await asyncio.sleep(random.uniform(0.35, 0.85))
                params = {"date": date_idx, "start": 0, "length": 250}
                resp = await sess.get(cls.IDX_BROKER_API, params=params, timeout=7.5)
                if resp.status_code == 200 and "application/json" in (resp.headers.get("content-type") or "").lower():
                    parsed = cls.parse_idx_broker_json(resp.json(), date_iso, "idx_official_public")
                    if parsed:
                        return {"status": "LIVE_SCRAPED", "rows": parsed, "source": "idx_official_public", "message": ""}
                elif resp.status_code in (403, 429, 503):
                    logger.info(f"[IDXBrokerScraper] L1 HTTP hit status {resp.status_code}; escalating to Playwright passive capture.")
        except Exception as exc:
            logger.debug(f"[IDXBrokerScraper] L1 Stealth HTTP failed: {exc}")

        # Layer 2: Headless Playwright Passive XHR Interception (bounded by Semaphore(1) for 1GB container safety)
        pw_res = await cls._fetch_via_playwright_stealth(date_idx=date_idx, date_iso=date_iso)
        if pw_res["rows"] or pw_res["status"] == "CAPTCHA_GATED":
            return pw_res

        return {
            "status": "AUTH_REQUIRED_OR_UNCONFIGURED",
            "rows": [],
            "source": "",
            "message": (
                "Live IDX broker endpoint sedang membatasi akses otomatis atau token Stockbit/GoAPI belum diatur di .env. "
                "Anda dapat mengimpor data CSV/JSON resmi di panel Import agar grafik & Bandar Detector langsung aktif."
            ),
        }

    @classmethod
    async def _fetch_via_playwright_stealth(cls, date_idx: str, date_iso: str) -> Dict[str, Any]:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return {"status": "UNAVAILABLE", "rows": [], "source": "", "message": "Playwright unavailable"}

        sem = _get_playwright_sem()
        if sem.locked():
            return {"status": "BUSY", "rows": [], "source": "", "message": "Scraper sedang aktif pada sesi lain."}

        async with sem:
            captured_payloads: List[Any] = []
            captcha_detected = False
            browser = None
            try:
                async with async_playwright() as p:
                    browser = await p.chromium.launch(
                        headless=True,
                        args=[
                            "--disable-blink-features=AutomationControlled",
                            "--no-sandbox",
                            "--disable-dev-shm-usage",
                        ],
                    )
                    context = await browser.new_context(
                        user_agent=random.choice(_STEALTH_USER_AGENTS),
                        locale="id-ID",
                        timezone_id="Asia/Jakarta",
                        viewport={"width": 1366, "height": 768},
                    )
                    page = await context.new_page()
                    await page.add_init_script(
                        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                    )

                    async def _on_response(res) -> None:
                        try:
                            if "GetBrokerSummary" in res.url and res.status == 200:
                                captured_payloads.append(await res.json())
                        except Exception:
                            pass

                    page.on("response", _on_response)
                    await asyncio.wait_for(
                        page.goto(cls.IDX_BROKER_PAGE, wait_until="domcontentloaded", timeout=10000),
                        timeout=12.0,
                    )
                    await asyncio.sleep(1.5)
                    html_low = (await page.content()).lower()
                    if any(marker in html_low for marker in ("verify you are human", "cf-turnstile", "g-recaptcha", "hcaptcha")):
                        captcha_detected = True

                    if not captured_payloads and not captcha_detected:
                        # Passive fetch inside same warmed browser context without clicking challenges
                        api_url = f"{cls.IDX_BROKER_API}?date={date_idx}&start=0&length=250"
                        json_data = await asyncio.wait_for(
                            page.evaluate(
                                """async (url) => {
                                    const r = await fetch(url, {headers: {'Accept': 'application/json'}});
                                    return r.ok ? await r.json() : null;
                                }""",
                                api_url,
                            ),
                            timeout=6.0,
                        )
                        if json_data:
                            captured_payloads.append(json_data)
            except Exception as exc:
                logger.debug(f"[IDXBrokerScraper] L2 Playwright stealth error: {exc}")
            finally:
                if browser is not None:
                    try:
                        await browser.close()
                    except Exception:
                        pass

            if captcha_detected:
                return {
                    "status": "CAPTCHA_GATED",
                    "rows": [],
                    "source": "",
                    "message": "Portal IDX menampilkan tantangan anti-bot interaktif (CAPTCHA). Gunakan impor CSV/JSON atau token resmi di .env.",
                }

            for payload in captured_payloads:
                rows = cls.parse_idx_broker_json(payload, date_iso, "idx_playwright_stealth")
                if rows:
                    return {"status": "LIVE_SCRAPED", "rows": rows, "source": "idx_playwright_stealth", "message": ""}

            return {"status": "UNAVAILABLE", "rows": [], "source": "", "message": ""}

    @classmethod
    async def _fetch_stockbit_authorized(
        cls,
        token: str,
        ticker: str,
        date_iso: str,
        board: str,
        investor_type: str,
    ) -> Dict[str, Any]:
        """Adapter for user-supplied authorized Stockbit Bearer session JWT (never hardcoded)."""
        board_map = {"ALL": "MARKET_BOARD_ALL", "RG": "MARKET_BOARD_REGULER", "NG": "MARKET_BOARD_NEGO", "TN": "MARKET_BOARD_TUNAI"}
        inv_map = {"ALL": "INVESTOR_TYPE_ALL", "FOREIGN": "INVESTOR_TYPE_FOREIGN", "DOMESTIC": "INVESTOR_TYPE_DOMESTIC"}
        url = f"https://exodus.stockbit.com/marketdetpkg/v2/data-detector/broker-summary/{ticker.upper().strip()}"
        headers = {"Authorization": f"Bearer {token.strip()}", "Accept": "application/json", "User-Agent": _STEALTH_USER_AGENTS[0]}
        params = {
            "start_date": date_iso,
            "end_date": date_iso,
            "transaction_type": "TRANSACTION_TYPE_NET",
            "market_board": board_map.get(board.upper(), "MARKET_BOARD_REGULER"),
            "investor_type": inv_map.get(investor_type.upper(), "INVESTOR_TYPE_ALL"),
        }
        try:
            client = get_http_client()
            resp = await client.get(url, headers=headers, params=params, timeout=8.0)
            if resp.status_code != 200:
                return {"status": "AUTH_REQUIRED_OR_UNCONFIGURED", "rows": [], "source": "stockbit_api", "message": f"Stockbit HTTP {resp.status_code}"}
            data = (resp.json() or {}).get("data") or {}
            bs = data.get("broker_summary") or {}
            rows: List[Dict[str, Any]] = []
            for side_key, is_buy in (("brokers_buy", True), ("brokers_sell", False)):
                for it in bs.get(side_key) or []:
                    code = str(it.get("netbs_broker_code") or "").upper().strip()
                    if not code:
                        continue
                    val = abs(float(it.get("bval") if is_buy else it.get("sval") or it.get("netbs_buy_val" if is_buy else "netbs_sell_val") or 0.0))
                    lot = abs(float(it.get("blot") if is_buy else it.get("slot") or 0.0))
                    avg = float(it.get("netbs_buy_avg_price" if is_buy else "netbs_sell_avg_price") or 0.0)
                    rows.append({
                        "trade_date": date_iso,
                        "broker_code": code,
                        "broker_name": str(it.get("type") or ""),
                        "broker_group": infer_broker_group(code, str(it.get("type") or "")),
                        "symbol": ticker.upper().strip(),
                        "board": board.upper(),
                        "investor_type": investor_type.upper(),
                        "buy_val": val if is_buy else 0.0,
                        "buy_lot": lot if is_buy else 0.0,
                        "buy_freq": 0,
                        "buy_avg": avg if is_buy else 0.0,
                        "sell_val": val if not is_buy else 0.0,
                        "sell_lot": lot if not is_buy else 0.0,
                        "sell_freq": 0,
                        "sell_avg": avg if not is_buy else 0.0,
                        "net_val": val if is_buy else -val,
                        "net_lot": lot if is_buy else -lot,
                        "source": "stockbit_api",
                    })
            return {"status": "LIVE_SCRAPED" if rows else "UNAVAILABLE", "rows": rows, "source": "stockbit_api", "message": ""}
        except Exception as exc:
            logger.debug(f"[IDXBrokerScraper] Stockbit adapter failed: {exc}")
            return {"status": "UNAVAILABLE", "rows": [], "source": "", "message": ""}

    @classmethod
    async def _fetch_goapi_idx(cls, api_key: str, ticker: str, date_iso: str) -> Dict[str, Any]:
        url = f"https://api.goapi.io/stock/idx/{ticker.upper().strip()}/broker_summary"
        headers = {"X-API-KEY": api_key.strip(), "Accept": "application/json"}
        try:
            client = get_http_client()
            resp = await client.get(url, headers=headers, params={"date": date_iso}, timeout=7.5)
            if resp.status_code != 200:
                return {"status": "UNAVAILABLE", "rows": [], "source": "", "message": ""}
            raw = ((resp.json() or {}).get("data") or {}).get("results") or []
            rows: List[Dict[str, Any]] = []
            for item in raw:
                code = str(item.get("code") or "").upper().strip()
                if not code:
                    continue
                side = str(item.get("side") or "").upper()
                val = float(item.get("value") or 0.0)
                lot = float(item.get("lot") or 0.0)
                avg = float(item.get("avg") or 0.0)
                is_buy = side == "BUY"
                rows.append({
                    "trade_date": date_iso,
                    "broker_code": code,
                    "broker_name": "",
                    "broker_group": infer_broker_group(code),
                    "symbol": ticker.upper().strip(),
                    "board": str(item.get("market") or "RG").upper(),
                    "investor_type": str(item.get("investor") or "ALL").upper(),
                    "buy_val": val if is_buy else 0.0,
                    "buy_lot": lot if is_buy else 0.0,
                    "buy_freq": 0,
                    "buy_avg": avg if is_buy else 0.0,
                    "sell_val": val if not is_buy else 0.0,
                    "sell_lot": lot if not is_buy else 0.0,
                    "sell_freq": 0,
                    "sell_avg": avg if not is_buy else 0.0,
                    "net_val": val if is_buy else -val,
                    "net_lot": lot if is_buy else -lot,
                    "source": "goapi_idx",
                })
            return {"status": "LIVE_SCRAPED" if rows else "UNAVAILABLE", "rows": rows, "source": "goapi_idx", "message": ""}
        except Exception as exc:
            logger.debug(f"[IDXBrokerScraper] GoAPI adapter failed: {exc}")
            return {"status": "UNAVAILABLE", "rows": [], "source": "", "message": ""}

    @classmethod
    async def fetch_live_idx_prices(cls, symbols: List[str]) -> Dict[str, float]:
        """Hydrate authentic current IDX stock prices from YahooFinanceScraper/DB for 4-Quadrant calculations."""
        clean_syms = [s.upper().strip() for s in symbols if s and s != "__MARKET__"][:40]
        if not clean_syms:
            return {}
        prices: Dict[str, float] = {}
        try:
            from app.services.market_data_service import MarketDataService

            async def _fetch_one(sym: str) -> Tuple[str, float]:
                try:
                    c = await MarketDataService.get_chart_data(f"{sym}.JK", "1D")
                    px = float((c or {}).get("current_price") or 0.0)
                    return sym, px
                except Exception:
                    return sym, 0.0

            res_pairs = await asyncio.gather(*(_fetch_one(s) for s in clean_syms), return_exceptions=True)
            for p in res_pairs:
                if isinstance(p, tuple) and p[1] > 0:
                    prices[p[0]] = p[1]
        except Exception as exc:
            logger.debug(f"[IDXBrokerScraper] Live price hydration skipped: {exc}")
        return prices
