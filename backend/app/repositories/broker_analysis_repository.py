"""Async PostgreSQL Repository for IDX Broker Summary snapshots and saved analyses."""

from typing import Any, Dict, List, Optional, Sequence
from sqlalchemy import delete, desc, distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.broker_summary_model import IDXBrokerSnapshot, IDXSavedBrokerAnalysis


class BrokerAnalysisRepository:
    """Encapsulates asyncpg queries for IDX broker summary snapshots and saved bookmarks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert_snapshots(self, rows: Sequence[Dict[str, Any]]) -> int:
        if not rows:
            return 0
        trade_dates = {str(r["trade_date"]) for r in rows}
        symbols = {str(r.get("symbol") or "__MARKET__").upper() for r in rows}
        boards = {str(r.get("board") or "RG").upper() for r in rows}
        investors = {str(r.get("investor_type") or "ALL").upper() for r in rows}
        brokers = {str(r["broker_code"]).upper() for r in rows}

        await self.session.execute(
            delete(IDXBrokerSnapshot).where(
                IDXBrokerSnapshot.trade_date.in_(trade_dates),
                IDXBrokerSnapshot.symbol.in_(symbols),
                IDXBrokerSnapshot.board.in_(boards),
                IDXBrokerSnapshot.investor_type.in_(investors),
                IDXBrokerSnapshot.broker_code.in_(brokers),
            )
        )

        objects = [
            IDXBrokerSnapshot(
                trade_date=str(r["trade_date"]),
                broker_code=str(r["broker_code"]).upper()[:16],
                broker_name=str(r.get("broker_name") or "")[:128],
                broker_group=str(r.get("broker_group") or "LOCAL").upper()[:16],
                symbol=str(r.get("symbol") or "__MARKET__").upper()[:16],
                board=str(r.get("board") or "RG").upper()[:8],
                investor_type=str(r.get("investor_type") or "ALL").upper()[:16],
                buy_val=float(r.get("buy_val") or 0.0),
                buy_lot=float(r.get("buy_lot") or 0.0),
                buy_freq=int(r.get("buy_freq") or 0),
                buy_avg=float(r.get("buy_avg") or 0.0),
                sell_val=float(r.get("sell_val") or 0.0),
                sell_lot=float(r.get("sell_lot") or 0.0),
                sell_freq=int(r.get("sell_freq") or 0),
                sell_avg=float(r.get("sell_avg") or 0.0),
                net_val=float(r.get("net_val") if r.get("net_val") is not None else (float(r.get("buy_val") or 0.0) - float(r.get("sell_val") or 0.0))),
                net_lot=float(r.get("net_lot") if r.get("net_lot") is not None else (float(r.get("buy_lot") or 0.0) - float(r.get("sell_lot") or 0.0))),
                source=str(r.get("source") or "idx_official_public")[:48],
            )
            for r in rows
        ]
        self.session.add_all(objects)
        await self.session.flush()
        return len(objects)

    async def get_available_dates(self, limit: int = 30) -> List[str]:
        stmt = (
            select(distinct(IDXBrokerSnapshot.trade_date))
            .order_by(desc(IDXBrokerSnapshot.trade_date))
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return [str(d) for d in res.scalars().all() if d]

    async def get_snapshots(
        self,
        trade_date: Optional[str] = None,
        broker_code: Optional[str] = None,
        symbol: Optional[str] = None,
        board: Optional[str] = None,
        investor_type: Optional[str] = None,
        limit: int = 500,
    ) -> List[IDXBrokerSnapshot]:
        stmt = select(IDXBrokerSnapshot)
        if trade_date:
            stmt = stmt.where(IDXBrokerSnapshot.trade_date == trade_date)
        if broker_code:
            stmt = stmt.where(IDXBrokerSnapshot.broker_code == broker_code.upper().strip())
        if symbol:
            stmt = stmt.where(IDXBrokerSnapshot.symbol == symbol.upper().strip())
        if board and board.upper() != "ALL":
            stmt = stmt.where(IDXBrokerSnapshot.board == board.upper().strip())
        if investor_type and investor_type.upper() != "ALL":
            stmt = stmt.where(IDXBrokerSnapshot.investor_type == investor_type.upper().strip())
        stmt = stmt.order_by(desc(IDXBrokerSnapshot.trade_date)).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_recent_net_history_for_broker(
        self,
        broker_code: str,
        symbols: Sequence[str],
        end_date: str,
        days: int = 7,
    ) -> Dict[str, List[float]]:
        if not symbols:
            return {}
        dates_stmt = (
            select(distinct(IDXBrokerSnapshot.trade_date))
            .where(
                IDXBrokerSnapshot.broker_code == broker_code.upper(),
                IDXBrokerSnapshot.trade_date <= end_date,
            )
            .order_by(desc(IDXBrokerSnapshot.trade_date))
            .limit(days)
        )
        d_res = await self.session.execute(dates_stmt)
        target_dates = sorted(str(d) for d in d_res.scalars().all() if d)
        if not target_dates:
            return {}

        rows_stmt = select(IDXBrokerSnapshot).where(
            IDXBrokerSnapshot.broker_code == broker_code.upper(),
            IDXBrokerSnapshot.symbol.in_([s.upper() for s in symbols]),
            IDXBrokerSnapshot.trade_date.in_(target_dates),
        )
        r_res = await self.session.execute(rows_stmt)
        by_sym_date: Dict[str, Dict[str, float]] = {}
        for row in r_res.scalars().all():
            by_sym_date.setdefault(row.symbol, {})[row.trade_date] = (
                by_sym_date.get(row.symbol, {}).get(row.trade_date, 0.0) + float(row.net_val)
            )
        return {
            sym.upper(): [by_sym_date.get(sym.upper(), {}).get(dt, 0.0) for dt in target_dates]
            for sym in symbols
        }

    async def save_analysis(
        self,
        title: str,
        trade_date: str,
        broker_code: Optional[str],
        symbol: Optional[str],
        view_mode: str,
        filters: Dict[str, Any],
        snapshot_payload: Dict[str, Any],
        notes: str = "",
    ) -> IDXSavedBrokerAnalysis:
        item = IDXSavedBrokerAnalysis(
            title=title[:160],
            trade_date=trade_date,
            broker_code=broker_code.upper() if broker_code else None,
            symbol=symbol.upper() if symbol else None,
            view_mode=view_mode,
            filters_json=filters,
            snapshot_payload=snapshot_payload,
            notes=notes,
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def list_saved_analyses(self, limit: int = 30) -> List[IDXSavedBrokerAnalysis]:
        stmt = select(IDXSavedBrokerAnalysis).order_by(desc(IDXSavedBrokerAnalysis.created_at)).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_saved_analysis(self, saved_id: int) -> Optional[IDXSavedBrokerAnalysis]:
        stmt = select(IDXSavedBrokerAnalysis).where(IDXSavedBrokerAnalysis.id == saved_id)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def delete_saved_analysis(self, saved_id: int) -> bool:
        res = await self.session.execute(
            delete(IDXSavedBrokerAnalysis).where(IDXSavedBrokerAnalysis.id == saved_id)
        )
        return (res.rowcount or 0) > 0
