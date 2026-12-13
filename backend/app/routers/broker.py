"""Zero-Logic Controller Router for standalone Broker Analysis Suite (/api/v1/idx/broker-analysis)."""

from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.schemas.broker_schema import BrokerAnalysisResponse, BrokerImportRequest, BrokerSaveRequest
from app.services.auth_service import get_current_account
from app.services.broker_analysis_service import BrokerAnalysisService

router = APIRouter(prefix="/api/v1/idx/broker-analysis", tags=["IDX Broker Analysis"])


@router.get("", response_model=BrokerAnalysisResponse)
async def get_broker_analysis(
    view_mode: Literal["activity", "transaction", "stock"] = Query(default="transaction"),
    trade_date: Optional[str] = Query(default=None),
    broker_code: Optional[str] = Query(default="XL"),
    symbol: Optional[str] = Query(default=None),
    board: str = Query(default="RG"),
    investor_type: str = Query(default="ALL"),
    value_mode: str = Query(default="NET"),
    top_limit: int = Query(default=20, ge=5, le=100),
    force_sync: bool = Query(default=False),
) -> BrokerAnalysisResponse:
    return await BrokerAnalysisService.get_analysis(
        view_mode=view_mode,
        trade_date=trade_date,
        broker_code=broker_code,
        symbol=symbol,
        board=board,
        investor_type=investor_type,
        value_mode=value_mode,
        top_limit=top_limit,
        force_sync=force_sync,
    )


@router.post("/import", dependencies=[Depends(get_current_account)])
async def import_broker_snapshot(request: BrokerImportRequest):
    return await BrokerAnalysisService.import_user_snapshot(request)


@router.post("/save", dependencies=[Depends(get_current_account)])
async def save_broker_analysis(request: BrokerSaveRequest):
    return await BrokerAnalysisService.save_snapshot_bookmark(request)


@router.get("/saved")
async def list_saved_broker_analyses():
    return await BrokerAnalysisService.list_saved_snapshots()


@router.get("/saved/{saved_id}")
async def get_saved_broker_analysis(saved_id: int):
    item = await BrokerAnalysisService.get_saved_snapshot_detail(saved_id)
    if not item:
        raise HTTPException(status_code=404, detail="Saved broker analysis not found")
    return item


@router.delete("/saved/{saved_id}", dependencies=[Depends(get_current_account)])
async def delete_saved_broker_analysis(saved_id: int):
    return await BrokerAnalysisService.delete_saved_snapshot(saved_id)


@router.get("/export")
async def export_broker_snapshot(
    format: Literal["csv", "json"] = Query(default="csv"),
    trade_date: Optional[str] = Query(default=None),
    broker_code: Optional[str] = Query(default=None),
    symbol: Optional[str] = Query(default=None),
):
    body, media_type = await BrokerAnalysisService.export_snapshot(
        fmt=format,
        trade_date=trade_date,
        broker_code=broker_code,
        symbol=symbol,
    )
    ext = "json" if format == "json" else "csv"
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="idx_broker_summary.{ext}"'},
    )
