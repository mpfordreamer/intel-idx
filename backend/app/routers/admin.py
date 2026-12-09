"""Thin FastAPI router for Super Admin Terminal (/api/v1/admin/*), zero business logic."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, status

from app.models.auth_model import AuthAccount
from app.schemas.admin_schema import (
    AdminAiSetupResponse,
    AdminAiSetupUpdateRequest,
    AdminGatewayProbeRequest,
    AdminGatewayProbeResponse,
    AdminLogsResponse,
    AdminOverviewResponse,
    AdminUserActivityResponse,
    AdminUserOut,
    AdminUsersListResponse,
    AdminUserUpdateRequest,
    DiscoveredGatewayModelsOut,
)
from app.services.admin_service import AdminService, require_super_admin

router = APIRouter(prefix="/api/v1/admin", tags=["Super Admin Terminal"])
admin_service = AdminService()


@router.get("/overview", response_model=AdminOverviewResponse, status_code=status.HTTP_200_OK)
async def get_admin_overview(current_admin: AuthAccount = Depends(require_super_admin)):
    return await admin_service.get_overview(current_admin)


@router.get("/users", response_model=AdminUsersListResponse, status_code=status.HTTP_200_OK)
async def list_admin_users(
    search: Optional[str] = Query(default=None),
    role: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.list_users(search=search, role=role, status_filter=status_filter, limit=limit)


@router.patch("/users/{account_id}", response_model=AdminUserOut, status_code=status.HTTP_200_OK)
async def update_admin_user(
    account_id: int,
    payload: AdminUserUpdateRequest,
    request: Request,
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.update_user(current_admin=current_admin, account_id=account_id, payload=payload, request=request)


@router.delete("/users/{account_id}", status_code=status.HTTP_200_OK)
async def delete_admin_user(
    account_id: int,
    request: Request,
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.delete_user(current_admin=current_admin, account_id=account_id, request=request)


@router.get("/users/{account_id}/activity", response_model=AdminUserActivityResponse, status_code=status.HTTP_200_OK)
async def track_admin_user_activity(
    account_id: int,
    limit: int = Query(default=60, ge=1, le=200),
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.get_user_activity(account_id=account_id, limit=limit)


@router.get("/logs", response_model=AdminLogsResponse, status_code=status.HTTP_200_OK)
async def get_admin_logs(
    source: str = Query(default="all"),
    actor: Optional[str] = Query(default=None),
    level: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=120, ge=1, le=500),
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.get_logs(source=source, actor=actor, level=level, search=search, limit=limit)


@router.get("/ai-setup", response_model=AdminAiSetupResponse, status_code=status.HTTP_200_OK)
async def get_admin_ai_setup(current_admin: AuthAccount = Depends(require_super_admin)):
    return await admin_service.get_ai_setup()


@router.put("/ai-setup", response_model=AdminAiSetupResponse, status_code=status.HTTP_200_OK)
async def update_admin_ai_setup(
    payload: AdminAiSetupUpdateRequest,
    request: Request,
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.update_ai_setup(current_admin=current_admin, payload=payload, request=request)


@router.get("/ai-setup/models", response_model=list[DiscoveredGatewayModelsOut], status_code=status.HTTP_200_OK)
async def discover_admin_ai_models(current_admin: AuthAccount = Depends(require_super_admin)):
    return await admin_service.discover_all_gateway_models()


@router.post("/ai-setup/probe", response_model=AdminGatewayProbeResponse, status_code=status.HTTP_200_OK)
async def probe_admin_ai_gateway(
    payload: AdminGatewayProbeRequest,
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.probe_gateway(payload.gateway)


@router.post("/ai-setup/reset-circuit-breakers", status_code=status.HTTP_200_OK)
async def reset_admin_circuit_breakers(
    request: Request,
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.reset_circuit_breakers(current_admin=current_admin, request=request)


@router.get("/sector-recaps", status_code=status.HTTP_200_OK)
async def get_admin_sector_recaps(
    sector: str = Query(default="all"),
    year: str = Query(default="all"),
    limit: int = Query(default=40, ge=1, le=120),
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.get_sector_recaps(sector=sector, year=year, limit=limit)


@router.post("/sector-recaps/sync", status_code=status.HTTP_200_OK)
async def sync_admin_sector_recaps(
    request: Request,
    current_admin: AuthAccount = Depends(require_super_admin),
):
    return await admin_service.sync_sector_recaps(current_admin=current_admin, request=request)
