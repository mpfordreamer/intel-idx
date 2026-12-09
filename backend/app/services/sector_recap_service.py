"""Sector Weekly & Monthly Recap Service: builds factual 2021-2027 cache archives and syncs to Qdrant RAG."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.utils.async_file_cache import read_json_async, write_json_atomic_async
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger

logger = get_logger("services.sector_recap")

CACHE_ROOT = Path(__file__).resolve().parent.parent.parent / "cache"
RECAP_INDEX_PATH = CACHE_ROOT / "recaps" / "latest_index.json"

SECTOR_FOLDERS: Tuple[str, ...] = ("idx", "us", "macro", "commodity", "crypto", "btc")
RECAP_YEARS: Tuple[int, ...] = (2021, 2022, 2023, 2024, 2025, 2026, 2027)
MONTH_NAMES: Tuple[str, ...] = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)
WEEK_NAMES: Tuple[str, ...] = ("week-1", "week-2", "week-3", "week-4")

# Real market benchmarks mapped per sector cache folder (zero synthetic proxies)
_SECTOR_BENCHMARKS: Dict[str, Dict[str, Any]] = {
    "idx": {"symbol": "IHSG", "yahoo": "^JKSE", "label": "IDX Equities (IHSG)"},
    "us": {"symbol": "SPX", "yahoo": "^GSPC", "label": "US Equities (S&P 500)"},
    "macro": {"symbol": "USDIDR", "yahoo": "IDR=X", "label": "Macro FX (USD/IDR)"},
    "commodity": {"symbol": "XAU", "yahoo": "GC=F", "binance": "PAXGUSDT", "label": "Gold & Commodities (XAU)"},
    "crypto": {"symbol": "BTC", "yahoo": "BTC-USD", "binance": "BTCUSDT", "label": "Crypto Market (BTC)"},
    "btc": {"symbol": "BTC", "yahoo": "BTC-USD", "binance": "BTCUSDT", "label": "Bitcoin Spot (BTC)"},
}

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


def week_bucket_for_day(day: int) -> str:
    """Map day-of-month (1-31) into fixed 4-week monthly folders."""
    if day <= 7:
        return "week-1"
    if day <= 14:
        return "week-2"
    if day <= 21:
        return "week-3"
    return "week-4"


def ensure_calendar_recap_folders(
    cache_root: Path = CACHE_ROOT,
    years: Tuple[int, ...] = RECAP_YEARS,
) -> int:
    """Create <sector>/<year>/<month>/week-1..4 directory tree inside every sector cache folder."""
    created = 0
    for sector in SECTOR_FOLDERS:
        sector_dir = cache_root / sector
        for yr in years:
            yr_dir = sector_dir / str(yr)
            for month_name in MONTH_NAMES:
                m_dir = yr_dir / month_name
                for wk in WEEK_NAMES:
                    w_dir = m_dir / wk
                    if not w_dir.exists():
                        w_dir.mkdir(parents=True, exist_ok=True)
                        created += 1
    return created


def _compute_bars_metrics(
    bars: List[Dict[str, Any]],
    *,
    sector: str,
    sma50_val: Optional[float],
) -> Optional[Dict[str, Any]]:
    """Calculate factual return %, high/low, drawdown %, and INVEST vs HOLD_CASH hint from real OHLCV."""
    valid = [b for b in bars if b.get("close") and float(b["close"]) > 0]
    if not valid:
        return None
    valid.sort(key=lambda x: int(x["time"]))
    start_px = float(valid[0].get("open") or valid[0]["close"])
    end_px = float(valid[-1]["close"])
    if start_px <= 0 or end_px <= 0:
        return None
    high_px = max(float(b.get("high") or b["close"]) for b in valid)
    low_px = min(float(b.get("low") or b["close"]) for b in valid)
    ret_pct = round(((end_px - start_px) / start_px) * 100.0, 2)

    peak = start_px
    max_dd = 0.0
    for b in valid:
        px = float(b["close"])
        if px > peak:
            peak = px
        if peak > 0:
            dd = ((px - peak) / peak) * 100.0
            if dd < max_dd:
                max_dd = dd

    above_sma50 = (end_px >= sma50_val) if (sma50_val and sma50_val > 0) else (ret_pct >= 0.0)
    if sector == "macro":
        # USD/IDR jump signals Rupiah pressure -> defensive cash stance; calmer/stronger IDR favors risk assets
        decision_hint = "HOLD_CASH" if (ret_pct >= 0.8 or (above_sma50 and ret_pct > 0.25)) else "INVEST"
    else:
        decision_hint = "INVEST" if (ret_pct >= 0.5 and above_sma50) or ret_pct >= 2.0 else "HOLD_CASH"

    return {
        "bars_count": len(valid),
        "start_date": datetime.fromtimestamp(int(valid[0]["time"]), tz=timezone.utc).strftime("%Y-%m-%d"),
        "end_date": datetime.fromtimestamp(int(valid[-1]["time"]), tz=timezone.utc).strftime("%Y-%m-%d"),
        "open": round(start_px, 2),
        "close": round(end_px, 2),
        "high": round(high_px, 2),
        "low": round(low_px, 2),
        "return_pct": ret_pct,
        "max_drawdown_pct": round(max_dd, 2),
        "above_sma50": bool(above_sma50),
        "sma50": round(sma50_val, 2) if sma50_val else None,
        "decision_hint": decision_hint,
    }


def _build_ai_statement(
    label: str,
    period_label: str,
    metrics: Dict[str, Any],
    sector: str,
) -> str:
    """Build factual analytical AI statement strictly from observed period OHLCV/trend metrics."""
    ret = float(metrics.get("return_pct") or 0.0)
    dd = float(metrics.get("max_drawdown_pct") or 0.0)
    close_px = metrics.get("close")
    sma50 = metrics.get("sma50")
    above_sma = bool(metrics.get("above_sma50"))
    hint = str(metrics.get("decision_hint") or "HOLD_CASH")
    sma_txt = (
        f"above 50-day average ({sma50})"
        if (sma50 and above_sma)
        else (f"below 50-day average ({sma50})" if sma50 else "within active trend baseline")
    )
    if sector == "macro":
        stance_txt = (
            "Hold USD/cash defensive liquidity as USD/IDR climbed"
            if hint == "HOLD_CASH"
            else "Favor risk asset accumulation as FX pressure stayed contained"
        )
    else:
        stance_txt = (
            "Stance favors gradual accumulation (INVEST) backed by positive momentum"
            if hint == "INVEST"
            else "Stance favors preserving cash (HOLD_CASH) until momentum and drawdown stabilize"
        )
    return (
        f"{label} [{period_label}]: closed at {close_px} ({ret:+.2f}%, max drawdown {dd:.2f}%), "
        f"trading {sma_txt}. {stance_txt}."
    )


def _needs_recap_write(out_path: Path, active_key: str, period_key: str) -> bool:
    """Write file if active period, missing on disk, or existing payload lacks ai_statement."""
    if period_key == active_key or not out_path.exists():
        return True
    try:
        existing = json.loads(out_path.read_text(encoding="utf-8"))
        return not bool(existing.get("ai_statement"))
    except Exception:
        return True


def _read_local_snapshot_facts(cache_root: Path = CACHE_ROOT) -> Dict[Tuple[int, str, str], List[Dict[str, Any]]]:
    """Load real recorded daily snapshots & weekly JSONL archives already stored in backend/cache."""
    grouped: Dict[Tuple[int, str, str], List[Dict[str, Any]]] = {}

    snap_dir = cache_root / "macro" / "snapshots"
    if snap_dir.exists():
        for p in sorted(snap_dir.glob("*.json")):
            try:
                dt = datetime.strptime(p.stem[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                payload = json.loads(p.read_text(encoding="utf-8"))
                p1 = ((payload.get("primary_focus_decision") or {}).get("priority_1_group_decision") or {})
                p2 = ((payload.get("primary_focus_decision") or {}).get("priority_2_subclass_selection") or {})
                key = (dt.year, MONTH_NAMES[dt.month - 1], week_bucket_for_day(dt.day))
                grouped.setdefault(key, []).append({
                    "date": p.stem[:10],
                    "group": p1.get("chosen_group"),
                    "winner": p2.get("chosen_asset_class"),
                    "regime": payload.get("macro_regime"),
                    "sub_agents": {
                        str(r.get("asset_class")): {
                            "score": r.get("best_horizon_score"),
                            "decision": r.get("best_horizon_decision"),
                        }
                        for r in (payload.get("sub_agent_reports") or [])
                        if isinstance(r, dict) and r.get("asset_class")
                    },
                })
            except Exception:
                continue

    for market_folder in ("idx", "us"):
        hist_path = cache_root / market_folder / "macro_weekly_history.jsonl"
        if hist_path.exists():
            try:
                for line in hist_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    row = json.loads(line)
                    raw_ts = str(row.get("timestamp") or row.get("date") or "")[:10]
                    if len(raw_ts) != 10:
                        continue
                    dt = datetime.strptime(raw_ts, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    key = (dt.year, MONTH_NAMES[dt.month - 1], week_bucket_for_day(dt.day))
                    grouped.setdefault(key, []).append({
                        "date": raw_ts,
                        "market": market_folder,
                        "stance": row.get("stance_badge"),
                        "macro_score": row.get("composite_macro_score"),
                    })
            except Exception:
                continue

    return grouped


class SectorRecapService:
    """Orchestrates multi-year factual sector recaps and Qdrant RAG indexing."""

    @staticmethod
    async def _fetch_binance_multi_year_daily(binance_sym: str, start_dt: datetime) -> List[Dict[str, Any]]:
        """Fetch real 1D spot klines from Binance starting from start_dt (up to 6+ years)."""
        client = get_http_client()
        start_ms = int(start_dt.timestamp() * 1000)
        end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        out: List[Dict[str, Any]] = []
        cursor = start_ms
        for _ in range(4):  # max 4 x 1000 days (~10.9 years)
            if cursor >= end_ms:
                break
            try:
                resp = await client.get(
                    "https://api.binance.com/api/v3/klines",
                    params={"symbol": binance_sym, "interval": "1d", "startTime": cursor, "limit": 1000},
                    headers={"User-Agent": _BROWSER_UA, "Accept": "application/json"},
                    timeout=8.0,
                )
                if resp.status_code != 200:
                    break
                rows = resp.json()
                if not isinstance(rows, list) or not rows:
                    break
                for r in rows:
                    if len(r) >= 6 and r[4] is not None:
                        out.append({
                            "time": int(r[0]) // 1000,
                            "open": float(r[1]),
                            "high": float(r[2]),
                            "low": float(r[3]),
                            "close": float(r[4]),
                        })
                last_close_ms = int(rows[-1][6]) if len(rows[-1]) > 6 else int(rows[-1][0])
                if len(rows) < 1000 or last_close_ms <= cursor:
                    break
                cursor = last_close_ms + 1
            except Exception as exc:
                logger.debug(f"[SectorRecap] Binance multi-year fetch skipped ({binance_sym}): {exc}")
                break
        return out

    @staticmethod
    async def _fetch_yahoo_multi_year_daily(yahoo_sym: str, start_dt: datetime) -> List[Dict[str, Any]]:
        """Fetch real 5Y+ 1D bars via Yahoo Finance v8 period1/period2 endpoints."""
        from app.services.market_data_service import YahooCrumbManager

        client = get_http_client()
        p1 = int(start_dt.timestamp())
        p2 = int(datetime.now(timezone.utc).timestamp())
        for host in ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com"):
            try:
                url = f"{host}/v8/finance/chart/{yahoo_sym}"
                params: Dict[str, Any] = {"interval": "1d", "period1": p1, "period2": p2}
                resp = await client.get(url, params=params, headers={"User-Agent": _BROWSER_UA}, timeout=10.0)
                if resp.status_code == 401:
                    crumb, cookies = await YahooCrumbManager.get_crumb_and_cookies(client)
                    if crumb:
                        params["crumb"] = crumb
                        resp = await client.get(
                            url, params=params, cookies=cookies, headers={"User-Agent": _BROWSER_UA}, timeout=10.0
                        )
                if resp.status_code != 200:
                    continue
                result = ((resp.json() or {}).get("chart") or {}).get("result") or []
                if not result:
                    continue
                ts_list = result[0].get("timestamp") or []
                q = ((result[0].get("indicators") or {}).get("quote") or [{}])[0]
                closes = q.get("close") or []
                opens = q.get("open") or []
                highs = q.get("high") or []
                lows = q.get("low") or []
                bars: List[Dict[str, Any]] = []
                for idx, ts_val in enumerate(ts_list):
                    c = closes[idx] if idx < len(closes) else None
                    if c is None or float(c) <= 0:
                        continue
                    c_f = float(c)
                    o_f = float(opens[idx]) if idx < len(opens) and opens[idx] else c_f
                    h_f = float(highs[idx]) if idx < len(highs) and highs[idx] else max(o_f, c_f)
                    l_f = float(lows[idx]) if idx < len(lows) and lows[idx] else min(o_f, c_f)
                    bars.append({"time": int(ts_val), "open": o_f, "high": h_f, "low": l_f, "close": c_f})
                if bars:
                    return bars
            except Exception as exc:
                logger.debug(f"[SectorRecap] Yahoo historical fetch failed ({host}/{yahoo_sym}): {exc}")
        return []

    @classmethod
    async def _fetch_frankfurter_usdidr(cls, start_dt: datetime) -> List[Dict[str, Any]]:
        """Fetch real USD/IDR daily closes from ECB/Frankfurter spanning 5+ years."""
        client = get_http_client()
        start_str = start_dt.strftime("%Y-%m-%d")
        end_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        try:
            resp = await client.get(
                f"https://api.frankfurter.app/{start_str}..{end_str}",
                params={"from": "USD", "to": "IDR"},
                timeout=10.0,
            )
            if resp.status_code != 200:
                return []
            rates = (resp.json() or {}).get("rates") or {}
            bars: List[Dict[str, Any]] = []
            for d_str, r_obj in sorted(rates.items()):
                val = (r_obj or {}).get("IDR")
                if not val or float(val) <= 0:
                    continue
                ts_val = int(datetime.strptime(d_str, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp())
                px = float(val)
                bars.append({"time": ts_val, "open": px, "high": px, "low": px, "close": px})
            return bars
        except Exception as exc:
            logger.debug(f"[SectorRecap] Frankfurter fallback skipped: {exc}")
            return []

    @classmethod
    async def _fetch_sector_daily_history(cls, sector: str, years_back: int = 5) -> Tuple[List[Dict[str, Any]], str]:
        """Fetch >=5Y real OHLCV history for one sector without synthetic values."""
        now_dt = datetime.now(timezone.utc)
        target_start = min(
            datetime(2021, 1, 1, tzinfo=timezone.utc),
            now_dt - timedelta(days=365 * max(5, years_back) + 14),
        )
        meta = _SECTOR_BENCHMARKS[sector]
        if meta.get("binance"):
            bars = await cls._fetch_binance_multi_year_daily(meta["binance"], target_start)
            if len(bars) >= 60:
                return bars, f"binance:{meta['binance']}"

        if meta.get("yahoo"):
            bars = await cls._fetch_yahoo_multi_year_daily(meta["yahoo"], target_start)
            if len(bars) >= 60:
                return bars, f"yahoo:{meta['yahoo']}"

        if sector == "macro":
            bars = await cls._fetch_frankfurter_usdidr(target_start)
            if len(bars) >= 60:
                return bars, "frankfurter:USDIDR"

        # Last factual fallback: reuse existing 5Y MarketDataService bars
        from app.services.market_data_service import MarketDataService
        chart = await MarketDataService.get_chart_data(meta["symbol"], timeframe="5Y")
        c_bars = (chart or {}).get("candles") or []
        if c_bars:
            return c_bars, f"market_data:{meta['symbol']}"
        return [], "unavailable"

    @classmethod
    async def build_and_sync_to_qdrant(
        cls,
        *,
        backfill_years: bool = True,
        years_back: int = 5,
        cache_root: Path = CACHE_ROOT,
        sync_qdrant: bool = True,
    ) -> Dict[str, Any]:
        """Ensure 2021-2027 week folders across all caches, compute factual recaps, and upsert into Qdrant."""
        from app.services.rag_knowledge_service import RAGKnowledgeService

        created_dirs = await asyncio.to_thread(ensure_calendar_recap_folders, cache_root)
        snapshot_facts = await asyncio.to_thread(_read_local_snapshot_facts, cache_root)

        eff_years_back = max(5, years_back) if backfill_years else 1
        sectors_bars = await asyncio.gather(
            *[cls._fetch_sector_daily_history(sec, years_back=eff_years_back) for sec in SECTOR_FOLDERS],
            return_exceptions=True,
        )

        recap_docs_for_qdrant: List[Dict[str, Any]] = []
        recent_entries: List[Dict[str, Any]] = []
        files_written = 0
        now_dt = datetime.now(timezone.utc)
        active_week_key = f"{now_dt.year}-{MONTH_NAMES[now_dt.month - 1]}-{week_bucket_for_day(now_dt.day)}"
        active_month_key = f"{now_dt.year}-{MONTH_NAMES[now_dt.month - 1]}"

        for sector, fetched in zip(SECTOR_FOLDERS, sectors_bars):
            bars: List[Dict[str, Any]] = []
            source_tag = "local_cache"
            if isinstance(fetched, tuple):
                bars, source_tag = fetched

            bars.sort(key=lambda b: int(b["time"]))
            closes_prefix: List[float] = []
            sma50_by_ts: Dict[int, float] = {}
            for b in bars:
                c = float(b["close"])
                closes_prefix.append(c)
                if len(closes_prefix) >= 50:
                    sma50_by_ts[int(b["time"])] = sum(closes_prefix[-50:]) / 50.0

            weekly_buckets: Dict[Tuple[int, str, str], List[Dict[str, Any]]] = {}
            monthly_buckets: Dict[Tuple[int, str], List[Dict[str, Any]]] = {}

            for b in bars:
                dt = datetime.fromtimestamp(int(b["time"]), tz=timezone.utc)
                if dt.year not in RECAP_YEARS:
                    continue
                m_name = MONTH_NAMES[dt.month - 1]
                w_name = week_bucket_for_day(dt.day)
                weekly_buckets.setdefault((dt.year, m_name, w_name), []).append(b)
                monthly_buckets.setdefault((dt.year, m_name), []).append(b)

            label = _SECTOR_BENCHMARKS[sector]["label"]
            symbol = _SECTOR_BENCHMARKS[sector]["symbol"]

            for (yr, m_name, w_name), w_bars in sorted(weekly_buckets.items()):
                end_ts = int(w_bars[-1]["time"])
                metrics = _compute_bars_metrics(w_bars, sector=sector, sma50_val=sma50_by_ts.get(end_ts))
                if not metrics:
                    continue
                local_obs = snapshot_facts.get((yr, m_name, w_name), [])
                period_key = f"{yr}-{m_name}-{w_name}"
                summary_text = (
                    f"{label} ({yr} {m_name.title()} {w_name.upper()}): {metrics['start_date']}..{metrics['end_date']}, "
                    f"close {metrics['close']} (return {metrics['return_pct']:+.2f}%, maxDD {metrics['max_drawdown_pct']:.2f}%). "
                    f"Bias: {metrics['decision_hint']}."
                )
                ai_statement = _build_ai_statement(label, f"{yr} {m_name.title()} {w_name.upper()}", metrics, sector)
                doc = {
                    "doc_id": f"recap_{sector}_{yr}_{m_name}_{w_name}",
                    "sector": sector,
                    "symbol": symbol,
                    "window": "1W",
                    "year": yr,
                    "month": m_name,
                    "week": w_name,
                    "period_key": period_key,
                    "source": source_tag,
                    "metrics": metrics,
                    "local_snapshots_count": len(local_obs),
                    "decision_hint": metrics["decision_hint"],
                    "return_pct": metrics["return_pct"],
                    "published_ts": end_ts,
                    "title": f"{label} {yr} {m_name} {w_name}",
                    "content": summary_text,
                    "ai_statement": ai_statement,
                    "updated_at": now_dt.isoformat().replace("+00:00", "Z"),
                }
                out_path = cache_root / sector / str(yr) / m_name / w_name / "weekly_recap.json"
                if _needs_recap_write(out_path, active_week_key, period_key):
                    await write_json_atomic_async(out_path, doc)
                    files_written += 1
                recap_docs_for_qdrant.append(doc)
                recent_entries.append({
                    "sector": sector,
                    "window": "1W",
                    "year": yr,
                    "month": m_name,
                    "week": w_name,
                    "period_key": period_key,
                    "return_pct": metrics["return_pct"],
                    "close": metrics["close"],
                    "decision_hint": metrics["decision_hint"],
                    "source": source_tag,
                    "summary": summary_text,
                    "ai_statement": ai_statement,
                    "published_ts": end_ts,
                })

            for (yr, m_name), m_bars in sorted(monthly_buckets.items()):
                end_ts = int(m_bars[-1]["time"])
                metrics = _compute_bars_metrics(m_bars, sector=sector, sma50_val=sma50_by_ts.get(end_ts))
                if not metrics:
                    continue
                period_key = f"{yr}-{m_name}"
                summary_text = (
                    f"{label} Month Recap ({yr} {m_name.title()}): close {metrics['close']} "
                    f"(return {metrics['return_pct']:+.2f}%, maxDD {metrics['max_drawdown_pct']:.2f}%). "
                    f"Bias: {metrics['decision_hint']}."
                )
                ai_statement = _build_ai_statement(label, f"{yr} {m_name.title()} Monthly", metrics, sector)
                doc = {
                    "doc_id": f"recap_{sector}_{yr}_{m_name}_monthly",
                    "sector": sector,
                    "symbol": symbol,
                    "window": "1M",
                    "year": yr,
                    "month": m_name,
                    "week": "monthly",
                    "period_key": period_key,
                    "source": source_tag,
                    "metrics": metrics,
                    "decision_hint": metrics["decision_hint"],
                    "return_pct": metrics["return_pct"],
                    "published_ts": end_ts,
                    "title": f"{label} {yr} {m_name} Monthly",
                    "content": summary_text,
                    "ai_statement": ai_statement,
                    "updated_at": now_dt.isoformat().replace("+00:00", "Z"),
                }
                out_path = cache_root / sector / str(yr) / m_name / "monthly_recap.json"
                if _needs_recap_write(out_path, active_month_key, period_key):
                    await write_json_atomic_async(out_path, doc)
                    files_written += 1
                recap_docs_for_qdrant.append(doc)
                recent_entries.append({
                    "sector": sector,
                    "window": "1M",
                    "year": yr,
                    "month": m_name,
                    "week": "monthly",
                    "period_key": period_key,
                    "return_pct": metrics["return_pct"],
                    "close": metrics["close"],
                    "decision_hint": metrics["decision_hint"],
                    "source": source_tag,
                    "summary": summary_text,
                    "ai_statement": ai_statement,
                    "published_ts": end_ts,
                })

        recent_entries.sort(key=lambda r: (int(r["published_ts"]), r["sector"]), reverse=True)
        qdrant_upserted = 0
        if sync_qdrant and recap_docs_for_qdrant:
            qdrant_upserted = await RAGKnowledgeService.upsert_sector_recaps(recap_docs_for_qdrant)

        index_payload = {
            "updated_at": now_dt.isoformat().replace("+00:00", "Z"),
            "active_week_key": active_week_key,
            "active_month_key": active_month_key,
            "years_covered": list(RECAP_YEARS),
            "sectors": list(SECTOR_FOLDERS),
            "total_recap_docs": len(recap_docs_for_qdrant),
            "files_written": files_written,
            "qdrant_upserted": qdrant_upserted,
            "items": recent_entries[:600],
        }
        await write_json_atomic_async(cache_root / "recaps" / "latest_index.json", index_payload)
        return {
            "status": "ok",
            "dirs_created": created_dirs,
            "files_written": files_written,
            "total_recap_docs": len(recap_docs_for_qdrant),
            "qdrant_upserted": qdrant_upserted,
            "active_week_key": active_week_key,
            "active_month_key": active_month_key,
        }

    @staticmethod
    def needs_rollover_sync(max_age_hours: int = 20) -> bool:
        """Return True when active week/month rolled over or recap index is missing/stale."""
        if not RECAP_INDEX_PATH.exists():
            return True
        try:
            data = json.loads(RECAP_INDEX_PATH.read_text(encoding="utf-8"))
            now_dt = datetime.now(timezone.utc)
            curr_w = f"{now_dt.year}-{MONTH_NAMES[now_dt.month - 1]}-{week_bucket_for_day(now_dt.day)}"
            curr_m = f"{now_dt.year}-{MONTH_NAMES[now_dt.month - 1]}"
            if data.get("active_week_key") != curr_w or data.get("active_month_key") != curr_m:
                return True
            ts_str = str(data.get("updated_at") or "").replace("Z", "+00:00")
            if not ts_str:
                return True
            age_sec = (now_dt - datetime.fromisoformat(ts_str)).total_seconds()
            return age_sec >= max_age_hours * 3600
        except Exception:
            return True

    @staticmethod
    def read_local_recap_snippets(
        sector: Optional[str] = None,
        window: Optional[str] = None,
        limit: int = 6,
    ) -> List[str]:
        """Fast synchronous fallback reading cached sector recap summaries."""
        if not RECAP_INDEX_PATH.exists():
            return []
        try:
            items = (json.loads(RECAP_INDEX_PATH.read_text(encoding="utf-8")) or {}).get("items") or []
            out: List[str] = []
            sec_f = sector.lower().strip() if sector and sector.lower() != "all" else None
            win_f = window.upper().strip() if window and window.upper() in ("1W", "1M") else None
            for it in items:
                if sec_f and str(it.get("sector")).lower() != sec_f:
                    continue
                if win_f and str(it.get("window")).upper() != win_f:
                    continue
                out.append(f"[Local Recap {it.get('window')} · {str(it.get('sector')).upper()}]: {it.get('summary')}")
                if len(out) >= limit:
                    break
            return out
        except Exception:
            return []

    @classmethod
    async def list_recaps_for_admin(
        cls,
        *,
        sector: str = "all",
        year: str = "all",
        limit: int = 40,
    ) -> Dict[str, Any]:
        """Return recap stats and filtered entries for /admin dashboard."""
        from app.services.rag_knowledge_service import RAGKnowledgeService

        data: Dict[str, Any] = {}
        if RECAP_INDEX_PATH.exists():
            try:
                data = await read_json_async(RECAP_INDEX_PATH)
            except Exception:
                data = {}
        items = data.get("items") or []
        sec_f = sector.lower().strip()
        yr_f = str(year).strip()
        filtered = [
            it for it in items
            if (sec_f in ("", "all") or str(it.get("sector")).lower() == sec_f)
            and (yr_f in ("", "all") or str(it.get("year")) == yr_f)
        ][: max(1, min(limit, 120))]
        qdrant_count = await RAGKnowledgeService.count_sector_recap_points()
        return {
            "status": "ok",
            "updated_at": data.get("updated_at"),
            "active_week_key": data.get("active_week_key"),
            "active_month_key": data.get("active_month_key"),
            "years_covered": list(RECAP_YEARS),
            "sectors": list(SECTOR_FOLDERS),
            "total_recap_docs": int(data.get("total_recap_docs") or len(items)),
            "qdrant_sector_recap_points": qdrant_count,
            "items": filtered,
        }
