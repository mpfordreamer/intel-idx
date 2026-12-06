"""Service Layer for Standalone Stockbit-style Broker Analysis Suite (/broker-analysis)."""

from __future__ import annotations

import csv
import io
import json
import re
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from app.models.broker_summary_model import IDXBrokerSnapshot
from app.repositories.broker_analysis_repository import BrokerAnalysisRepository
from app.schemas.broker_schema import (
    BandarDetectorSummary,
    BrokerAnalysisResponse,
    BrokerImportRequest,
    BrokerRowItem,
    BrokerSaveRequest,
    QuadrantCounts,
)
from app.scrapers.idx_broker_scraper import IDXBrokerScraper, infer_broker_group
from app.utils.db_session import async_session_factory
from app.utils.logger import get_logger

logger = get_logger("services.broker_analysis")

KNOWN_IDX_BROKERS: Dict[str, str] = {
    "XL": "Stockbit Sekuritas Digital",
    "YP": "Mirae Asset Sekuritas Indonesia",
    "PD": "Indo Premier Sekuritas",
    "XC": "Ajaib Sekuritas Asia",
    "CC": "Mandiri Sekuritas",
    "NI": "BNI Sekuritas",
    "OD": "BRI Danareksa Sekuritas",
    "BK": "J.P. Morgan Sekuritas Indonesia",
    "AK": "UBS Sekuritas Indonesia",
    "KZ": "CLSA Sekuritas Indonesia",
    "ZP": "Maybank Sekuritas Indonesia",
    "RX": "Macquarie Sekuritas Indonesia",
    "SQ": "BCA Sekuritas",
    "GR": "Panin Sekuritas",
    "KK": "Phillip Sekuritas Indonesia",
    "MG": "Semesta Indovest Sekuritas",
}


def parse_shorthand_number(raw: Any) -> float:
    """Parse Stockbit shorthand numbers like '18.4B', '1.2M', '397.7K', '3,988' into float."""
    if isinstance(raw, (int, float)):
        return float(raw)
    txt = str(raw or "").strip().upper().replace("RP", "").replace("IDR", "").strip()
    if not txt or txt == "-":
        return 0.0
    txt = txt.replace(",", "")
    mult = 1.0
    if txt.endswith("T"):
        mult, txt = 1e12, txt[:-1]
    elif txt.endswith("B"):
        mult, txt = 1e9, txt[:-1]
    elif txt.endswith("M"):
        mult, txt = 1e6, txt[:-1]
    elif txt.endswith("K"):
        mult, txt = 1e3, txt[:-1]
    try:
        return float(txt) * mult
    except ValueError:
        return 0.0


def classify_quadrant(net_val: float, avg_price: float, last_price: Optional[float]) -> Tuple[Optional[str], Optional[float]]:
    """
    Classify broker stock activity into Stockbit's 4 Quadrants matching X-axis (Last Price vs Avg):
    - price_diff_pct = (last_price - avg_price) / avg_price * 100
    - >= 0% (Left side of 0% Last Price line) + Net Buy  -> BOUGHT_LOW  (bought cheaper than current price)
    - <  0% (Right side)                      + Net Buy  -> UNDERWATER  (average buy above current price)
    - >= 0% (Left side)                       + Net Sell -> SOLD_LOW    (sold below current price)
    - <  0% (Right side)                      + Net Sell -> SOLD_HIGH   (sold higher than current price)
    """
    if not last_price or last_price <= 0 or avg_price <= 0:
        return None, None
    diff_pct = round(((last_price - avg_price) / avg_price) * 100.0, 2)
    if net_val >= 0:
        return ("BOUGHT_LOW" if diff_pct >= 0.0 else "UNDERWATER"), diff_pct
    return ("SOLD_LOW" if diff_pct >= 0.0 else "SOLD_HIGH"), diff_pct


def _classify_acc_dist_status(ratio_pct: float) -> str:
    if ratio_pct >= 15.0:
        return "Big Acc"
    if ratio_pct >= 7.0:
        return "Normal Acc"
    if ratio_pct >= 2.0:
        return "Small Acc"
    if ratio_pct > -2.0:
        return "Neutral"
    if ratio_pct > -7.0:
        return "Small Dist"
    if ratio_pct > -15.0:
        return "Normal Dist"
    return "Big Dist"


def compute_bandar_detector(
    buyers: Sequence[BrokerRowItem],
    sellers: Sequence[BrokerRowItem],
    last_price: Optional[float] = None,
) -> BandarDetectorSummary:
    """Compute Stockbit-parity Bandar Detector metrics (Top 1, Top 3, Top 5, Top 10 Net & Concentration)."""
    buy_sorted = sorted(buyers, key=lambda x: x.net_val, reverse=True)
    sell_sorted = sorted(sellers, key=lambda x: abs(x.net_val), reverse=True)
    total_turnover = sum(max(0.0, r.buy_val) for r in buyers) + sum(max(0.0, r.sell_val) for r in sellers)
    denom = max(total_turnover / 2.0, 1.0)

    def _top_k_net(k: int) -> Tuple[float, str]:
        net_k = sum(r.net_val for r in buy_sorted[:k]) + sum(r.net_val for r in sell_sorted[:k])
        ratio = (net_k / denom) * 100.0
        return round(net_k, 2), _classify_acc_dist_status(ratio)

    t1_net, t1_st = _top_k_net(1)
    t3_net, t3_st = _top_k_net(3)
    t5_net, t5_st = _top_k_net(5)
    t10_net, t10_st = _top_k_net(10)

    avg_ratio = ((t1_net + t3_net + t5_net) / (3.0 * denom)) * 100.0
    overall_status = _classify_acc_dist_status(avg_ratio)

    top3_buy_lots = sum(r.buy_lot for r in buy_sorted[:3])
    avg_buy_top3 = round(sum(r.buy_avg * r.buy_lot for r in buy_sorted[:3]) / top3_buy_lots, 2) if top3_buy_lots > 0 else None

    top3_sell_lots = sum(r.sell_lot for r in sell_sorted[:3])
    avg_sell_top3 = round(sum(r.sell_avg * r.sell_lot for r in sell_sorted[:3]) / top3_sell_lots, 2) if top3_sell_lots > 0 else None

    px_vs_avg = (
        round(((last_price - avg_buy_top3) / avg_buy_top3) * 100.0, 2)
        if (last_price and last_price > 0 and avg_buy_top3 and avg_buy_top3 > 0)
        else None
    )

    foreign_net = sum(r.net_val for r in [*buyers, *sellers] if r.broker_group == "FOREIGN")
    domestic_net = sum(r.net_val for r in [*buyers, *sellers] if r.broker_group != "FOREIGN")
    bcr = round((sum(abs(r.net_val) for r in buy_sorted[:3]) / denom) * 100.0, 2)

    return BandarDetectorSummary(
        overall_status=overall_status,
        top_1_net=t1_net,
        top_1_status=t1_st,
        top_3_net=t3_net,
        top_3_status=t3_st,
        top_5_net=t5_net,
        top_5_status=t5_st,
        top_10_net=t10_net,
        top_10_status=t10_st,
        bcr_pct=min(100.0, bcr),
        foreign_net_val=round(foreign_net, 2),
        domestic_net_val=round(domestic_net, 2),
        avg_buy_top3=avg_buy_top3,
        avg_sell_top3=avg_sell_top3,
        price_vs_avg_pct=px_vs_avg,
    )


def parse_import_rows(req: BrokerImportRequest) -> List[Dict[str, Any]]:
    """Parse authentic CSV/JSON broker snapshot exported or pasted by user into normalized rows."""
    date_iso, _ = IDXBrokerScraper.normalize_idx_date(req.trade_date)
    def_broker = (req.broker_code or "").upper().strip()
    def_sym = (req.symbol or "__MARKET__").upper().strip()
    parsed_items: List[Dict[str, Any]] = []

    if req.format == "json":
        raw_obj = json.loads(req.content)
        records = raw_obj if isinstance(raw_obj, list) else (raw_obj.get("rows") or raw_obj.get("data") or [])
    else:
        reader = csv.DictReader(io.StringIO(req.content.strip()))
        records = list(reader)

    for rec in records:
        if not isinstance(rec, dict):
            continue
        norm = {str(k).strip().lower(): v for k, v in rec.items()}
        b_code = str(norm.get("broker_code") or norm.get("broker") or norm.get("kode_broker") or def_broker).upper().strip()
        sym = str(norm.get("symbol") or norm.get("ticker") or norm.get("saham") or def_sym).upper().strip()
        if not b_code:
            continue

        b_val = parse_shorthand_number(norm.get("buy_val") or norm.get("b.val") or norm.get("bval") or 0)
        b_lot = parse_shorthand_number(norm.get("buy_lot") or norm.get("b.lot") or norm.get("blot") or 0)
        b_freq = int(parse_shorthand_number(norm.get("buy_freq") or norm.get("b.freq") or 0))
        b_avg = parse_shorthand_number(norm.get("buy_avg") or norm.get("b.avg") or norm.get("bavg") or 0)

        s_val = parse_shorthand_number(norm.get("sell_val") or norm.get("s.val") or norm.get("sval") or 0)
        s_lot = parse_shorthand_number(norm.get("sell_lot") or norm.get("s.lot") or norm.get("slot") or 0)
        s_freq = int(parse_shorthand_number(norm.get("sell_freq") or norm.get("s.freq") or 0))
        s_avg = parse_shorthand_number(norm.get("sell_avg") or norm.get("s.avg") or norm.get("savg") or 0)

        b_name = str(norm.get("broker_name") or req.broker_name or KNOWN_IDX_BROKERS.get(b_code, "")).strip()
        parsed_items.append({
            "trade_date": date_iso,
            "broker_code": b_code,
            "broker_name": b_name,
            "broker_group": infer_broker_group(b_code, b_name),
            "symbol": sym or "__MARKET__",
            "board": str(norm.get("board") or req.board).upper(),
            "investor_type": str(norm.get("investor_type") or req.investor_type).upper(),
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
            "source": "user_import",
        })
    return parsed_items


class BrokerAnalysisService:
    """Isolated Service Layer powering standalone /broker-analysis suite (Controller -> Service -> Repository)."""

    @classmethod
    async def get_analysis(
        cls,
        view_mode: Literal["activity", "transaction", "stock"] = "transaction",
        trade_date: Optional[str] = None,
        broker_code: Optional[str] = "XL",
        symbol: Optional[str] = None,
        board: str = "RG",
        investor_type: str = "ALL",
        value_mode: str = "NET",
        top_limit: int = 20,
        force_sync: bool = False,
    ) -> BrokerAnalysisResponse:
        date_iso, _ = IDXBrokerScraper.normalize_idx_date(trade_date)
        eff_broker = (broker_code or "XL").upper().strip() if view_mode != "stock" else None
        eff_symbol = symbol.upper().strip() if symbol else None
        availability = "DB_CACHED"
        msg = ""
        src_used = "postgresql_db"

        # 1. Read available dates & existing snapshots from PostgreSQL
        async with async_session_factory() as session:
            repo = BrokerAnalysisRepository(session)
            avail_dates = await repo.get_available_dates(limit=30)
            target_date = trade_date[:10] if trade_date else (avail_dates[0] if avail_dates else date_iso)

            rows = await repo.get_snapshots(
                trade_date=target_date,
                broker_code=eff_broker if view_mode != "stock" else None,
                symbol=eff_symbol if view_mode == "stock" else None,
                board=board,
                investor_type=investor_type,
                limit=500,
            )
            if not rows and eff_broker and view_mode != "stock":
                rows = await repo.get_snapshots(
                    trade_date=target_date,
                    broker_code=eff_broker,
                    board="ALL",
                    investor_type="ALL",
                    limit=500,
                )
            saved_list = await repo.list_saved_analyses(limit=30)

        # 2. If empty or force_sync requested, run Anti-Bot Scraper & persist into PostgreSQL
        if force_sync or not rows:
            scrape_res = await IDXBrokerScraper.fetch_with_anti_bot(
                trade_date=target_date,
                ticker=eff_symbol,
                broker_code=eff_broker,
                board=board,
                investor_type=investor_type,
            )
            scraped_rows = scrape_res.get("rows") or []
            if scraped_rows:
                async with async_session_factory() as session:
                    async with session.begin():
                        repo = BrokerAnalysisRepository(session)
                        await repo.upsert_snapshots(scraped_rows)
                        avail_dates = await repo.get_available_dates(limit=30)
                        rows = await repo.get_snapshots(
                            trade_date=target_date,
                            broker_code=eff_broker if view_mode != "stock" else None,
                            symbol=eff_symbol if view_mode == "stock" else None,
                            limit=500,
                        )
                availability = "LIVE_SCRAPED"
                src_used = scrape_res.get("source") or "idx_official_public"
            elif not rows:
                availability = "AUTH_REQUIRED_OR_UNCONFIGURED"
                msg = scrape_res.get("message") or "Belum ada data snapshot untuk filter yang dipilih."
                src_used = ""

        # 3. Hydrate Live IDX Prices + 7-Day Net History for Broker Activity/Quadrant charts
        row_items: List[BrokerRowItem] = []
        if rows:
            syms = list({r.symbol for r in rows if r.symbol and r.symbol != "__MARKET__"})
            live_prices = await IDXBrokerScraper.fetch_live_idx_prices(syms)

            hist_7d: Dict[str, List[float]] = {}
            if eff_broker and syms:
                async with async_session_factory() as session:
                    repo = BrokerAnalysisRepository(session)
                    hist_7d = await repo.get_recent_net_history_for_broker(eff_broker, syms[:50], target_date, days=7)

            for r in rows:
                l_px = live_prices.get(r.symbol)
                ref_avg = r.buy_avg if r.net_val >= 0 else (r.sell_avg or r.buy_avg)
                quadrant, diff_pct = classify_quadrant(r.net_val, ref_avg, l_px)
                row_items.append(
                    BrokerRowItem(
                        symbol=r.symbol,
                        broker_code=r.broker_code,
                        broker_name=r.broker_name or KNOWN_IDX_BROKERS.get(r.broker_code, ""),
                        broker_group=r.broker_group,
                        board=r.board,
                        investor_type=r.investor_type,
                        last_7d_nets=hist_7d.get(r.symbol, [r.net_val]),
                        buy_val=r.buy_val,
                        buy_lot=r.buy_lot,
                        buy_freq=r.buy_freq,
                        buy_avg=r.buy_avg,
                        sell_val=r.sell_val,
                        sell_lot=r.sell_lot,
                        sell_freq=r.sell_freq,
                        sell_avg=r.sell_avg,
                        net_val=r.net_val,
                        net_lot=r.net_lot,
                        last_price=l_px,
                        price_diff_pct=diff_pct,
                        quadrant=quadrant,  # type: ignore[arg-type]
                        source=r.source,
                    )
                )
            if any(it.source == "user_import" for it in row_items) and availability != "LIVE_SCRAPED":
                availability = "USER_IMPORTED"
                src_used = "user_import"

        is_gross = value_mode.upper() == "GROSS"
        top_buyers = sorted(
            [x for x in row_items if (x.buy_val > 0 if is_gross else x.net_val > 0)],
            key=lambda x: x.buy_val if is_gross else x.net_val,
            reverse=True,
        )[:top_limit]
        top_sellers = sorted(
            [x for x in row_items if (x.sell_val > 0 if is_gross else x.net_val < 0)],
            key=lambda x: x.sell_val if is_gross else abs(x.net_val),
            reverse=True,
        )[:top_limit]

        quad_points = [x for x in row_items if x.quadrant is not None][:top_limit]
        q_counts = QuadrantCounts(
            bought_low=sum(1 for x in quad_points if x.quadrant == "BOUGHT_LOW"),
            underwater=sum(1 for x in quad_points if x.quadrant == "UNDERWATER"),
            sold_low=sum(1 for x in quad_points if x.quadrant == "SOLD_LOW"),
            sold_high=sum(1 for x in quad_points if x.quadrant == "SOLD_HIGH"),
        )

        bandar = compute_bandar_detector(top_buyers, top_sellers) if (top_buyers or top_sellers) else None
        b_name = KNOWN_IDX_BROKERS.get(eff_broker or "", "") if eff_broker else ""
        if row_items and not b_name:
            b_name = row_items[0].broker_name

        narrative = await cls._build_ai_flow_narrative(
            view_mode=view_mode,
            broker_code=eff_broker,
            symbol=eff_symbol,
            top_buyers=top_buyers,
            top_sellers=top_sellers,
            bandar=bandar,
            q_counts=q_counts,
        )

        social_txt = cls._format_social_copy(
            trade_date=target_date,
            broker_code=eff_broker,
            symbol=eff_symbol,
            bandar=bandar,
            narrative=narrative,
        )

        return BrokerAnalysisResponse(
            status="success",
            availability_status=availability,  # type: ignore[arg-type]
            message=msg,
            trade_date=target_date,
            available_dates=avail_dates or [target_date],
            broker_code=eff_broker,
            broker_name=b_name,
            symbol=eff_symbol,
            view_mode=view_mode,
            filters={
                "board": board,
                "investor_type": investor_type,
                "value_mode": value_mode,
                "top_limit": top_limit,
            },
            top_buyers=top_buyers,
            top_sellers=top_sellers,
            quadrant_points=quad_points,
            quadrant_counts=q_counts,
            bandar_detector=bandar,
            ai_narrative=narrative,
            saved_count=len(saved_list),
            source=src_used,
            social_text=social_txt,
            formatted_social_text=social_txt,
        )

    @classmethod
    async def import_user_snapshot(cls, req: BrokerImportRequest) -> Dict[str, Any]:
        rows = parse_import_rows(req)
        if not rows:
            return {"status": "error", "inserted": 0, "message": "Tidak ada baris broker valid ditemukan pada CSV/JSON."}
        async with async_session_factory() as session:
            async with session.begin():
                repo = BrokerAnalysisRepository(session)
                inserted = await repo.upsert_snapshots(rows)
        return {"status": "success", "inserted": inserted, "trade_date": rows[0]["trade_date"]}

    @classmethod
    async def save_snapshot_bookmark(cls, req: BrokerSaveRequest) -> Dict[str, Any]:
        payload = req.snapshot_payload
        if payload is None:
            fresh = await cls.get_analysis(
                view_mode=req.view_mode if req.view_mode in ("activity", "transaction", "stock") else "transaction",  # type: ignore[arg-type]
                trade_date=req.trade_date,
                broker_code=req.broker_code,
                symbol=req.symbol,
                board=str(req.filters.get("board") or "RG"),
                investor_type=str(req.filters.get("investor_type") or "ALL"),
                value_mode=str(req.filters.get("value_mode") or "NET"),
            )
            payload = fresh.model_dump()

        async with async_session_factory() as session:
            async with session.begin():
                repo = BrokerAnalysisRepository(session)
                saved = await repo.save_analysis(
                    title=req.title,
                    trade_date=req.trade_date,
                    broker_code=req.broker_code,
                    symbol=req.symbol,
                    view_mode=req.view_mode,
                    filters=req.filters,
                    snapshot_payload=payload,
                    notes=req.notes,
                )
        return {"status": "success", "saved": saved.to_summary_dict()}

    @classmethod
    async def list_saved_snapshots(cls) -> Dict[str, Any]:
        async with async_session_factory() as session:
            repo = BrokerAnalysisRepository(session)
            items = await repo.list_saved_analyses(limit=30)
        return {"status": "success", "items": [i.to_summary_dict() for i in items]}

    @classmethod
    async def get_saved_snapshot_detail(cls, saved_id: int) -> Optional[Dict[str, Any]]:
        async with async_session_factory() as session:
            repo = BrokerAnalysisRepository(session)
            item = await repo.get_saved_analysis(saved_id)
        if not item:
            return None
        return {**item.to_summary_dict(), "payload": item.snapshot_payload}

    @classmethod
    async def delete_saved_snapshot(cls, saved_id: int) -> Dict[str, Any]:
        async with async_session_factory() as session:
            async with session.begin():
                repo = BrokerAnalysisRepository(session)
                ok = await repo.delete_saved_analysis(saved_id)
        return {"status": "success" if ok else "not_found", "deleted": ok}

    @classmethod
    async def export_snapshot(
        cls,
        fmt: Literal["csv", "json"],
        trade_date: Optional[str] = None,
        broker_code: Optional[str] = None,
        symbol: Optional[str] = None,
    ) -> Tuple[str, str]:
        async with async_session_factory() as session:
            repo = BrokerAnalysisRepository(session)
            rows = await repo.get_snapshots(
                trade_date=trade_date,
                broker_code=broker_code,
                symbol=symbol,
                limit=500,
            )
        if fmt == "json":
            data = [
                {
                    "trade_date": r.trade_date,
                    "broker_code": r.broker_code,
                    "broker_name": r.broker_name,
                    "broker_group": r.broker_group,
                    "symbol": r.symbol,
                    "board": r.board,
                    "investor_type": r.investor_type,
                    "buy_val": r.buy_val,
                    "buy_lot": r.buy_lot,
                    "buy_freq": r.buy_freq,
                    "buy_avg": r.buy_avg,
                    "sell_val": r.sell_val,
                    "sell_lot": r.sell_lot,
                    "sell_freq": r.sell_freq,
                    "sell_avg": r.sell_avg,
                    "net_val": r.net_val,
                    "net_lot": r.net_lot,
                    "source": r.source,
                }
                for r in rows
            ]
            return json.dumps(data, ensure_ascii=False, indent=2), "application/json"

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "trade_date", "broker_code", "broker_name", "broker_group", "symbol",
            "board", "investor_type", "buy_val", "buy_lot", "buy_freq", "buy_avg",
            "sell_val", "sell_lot", "sell_freq", "sell_avg", "net_val", "net_lot", "source",
        ])
        for r in rows:
            writer.writerow([
                r.trade_date, r.broker_code, r.broker_name, r.broker_group, r.symbol,
                r.board, r.investor_type, r.buy_val, r.buy_lot, r.buy_freq, r.buy_avg,
                r.sell_val, r.sell_lot, r.sell_freq, r.sell_avg, r.net_val, r.net_lot, r.source,
            ])
        return buf.getvalue(), "text/csv"

    @classmethod
    async def _build_ai_flow_narrative(
        cls,
        view_mode: str,
        broker_code: Optional[str],
        symbol: Optional[str],
        top_buyers: Sequence[BrokerRowItem],
        top_sellers: Sequence[BrokerRowItem],
        bandar: Optional[BandarDetectorSummary],
        q_counts: QuadrantCounts,
    ) -> str:
        if not top_buyers and not top_sellers:
            return ""
        target_lbl = symbol or broker_code or "IDX Market"
        b_top = ", ".join(f"{b.symbol if symbol is None else b.broker_code} (Rp {b.net_val/1e9:+,.1f}M)" for b in top_buyers[:3])
        s_top = ", ".join(f"{s.symbol if symbol is None else s.broker_code} (Rp {s.net_val/1e9:+,.1f}M)" for s in top_sellers[:3])
        if not bandar:
            return f"Arus beli utama pada {target_lbl} tercatat di {b_top or '-'}, sementara jual bersih terbesar pada {s_top or '-'}."

        base_summary = (
            f"1. Status Arus Bandar ({bandar.overall_status})\n"
            f"Top 3 broker mencatat net Rp {bandar.top_3_net/1e9:+,.2f} miliar (rasio konsentrasi {bandar.bcr_pct:.1f}%), "
            f"dengan arus asing bersih Rp {bandar.foreign_net_val/1e9:+,.2f} miliar vs domestik Rp {bandar.domestic_net_val/1e9:+,.2f} miliar.\n\n"
            f"2. Posisi Kuadran & Pembelian Terbesar\n"
            f"Emiten posisi Bought Low: {q_counts.bought_low}, Underwater: {q_counts.underwater}, Sold Low: {q_counts.sold_low}, Sold High: {q_counts.sold_high}. "
            f"Beli terkuat: {b_top or '-'} | Jual terkuat: {s_top or '-'}."
        )
        return re.sub(r"_", " ", base_summary)

    @classmethod
    def _format_social_copy(
        cls,
        trade_date: str,
        broker_code: Optional[str],
        symbol: Optional[str],
        bandar: Optional[BandarDetectorSummary],
        narrative: str,
    ) -> str:
        target = symbol or broker_code or "IDX BROKER SUMMARY"
        if not bandar:
            return f"📊 *IDX BROKER SUMMARY: {target}* ({trade_date})\nData belum tersedia dari feed publik."
        rec_label = "BUY" if "Acc" in bandar.overall_status else ("AVOID" if "Dist" in bandar.overall_status else "HOLD WATCH")
        return (
            f"📊 *IDX BROKER SUMMARY: {target}* ({trade_date})\n"
            f"🎯 Rekomendasi : {rec_label}\n"
            f"• Bandar Detector: {bandar.overall_status} (Top 3 Net Rp {bandar.top_3_net/1e9:+,.2f}M)\n\n"
            f"{narrative}\n\n"
            f"⚠️ Disclaimer: Analisis aliran dana broker bersifat edukatif."
        )
