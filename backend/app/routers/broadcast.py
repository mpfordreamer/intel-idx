"""
routers/broadcast.py — Dedicated Multi-Platform & Multi-Channel Broadcast Controller.
Exposes endpoints for WhatsApp, Telegram, Discord, and Website Feeds,
plus a unified multi-channel dispatch endpoint.
Strictly conforms to Controller-Service pattern: zero business logic in routes.
"""

from typing import List, Literal, Optional
from fastapi import APIRouter, Body, HTTPException, Query, status

from app.schemas.broadcast_schema import (
    BroadcastResponse,
    BroadcastWebsiteFeedItem,
    MultiChannelBroadcastRequest,
    PlatformBroadcastRequest,
    WebsiteFeedListResponse,
)
from app.services.broadcast_service import BroadcastService
from app.utils.logger import get_logger

logger = get_logger("routers.broadcast")

router = APIRouter(prefix="/api/v1/broadcast", tags=["Broadcast & Multi-Channel Alerting"])
broadcast_service = BroadcastService()


# =========================================================================
# 1. 📲 WHATSAPP BROADCAST ENDPOINT
# =========================================================================

@router.post(
    "/whatsapp",
    summary="Broadcast news analysis to WhatsApp",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
)
async def broadcast_whatsapp(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[Literal["idx", "us", "macro", "btc", "xau"]] = Query(
        default=None, description="Optional category fallback"
    ),
    target: Optional[str] = Query(default=None, description="Optional target phone override"),
):
    """
    Dispatches market intelligence alert to WhatsApp via WAHA.
    Target defaults to configured group ID or default phone number (6285128071646@c.us).
    Override target with a phone number (e.g. 6285183071646@c.us) for direct testing.
    Supports fan-out to other platforms via `also_broadcast_to`.
    """
    target_category = (request.category if request else None) or category or "idx"
    channels = ["whatsapp"]
    if request and request.also_broadcast_to:
        for ch in request.also_broadcast_to:
            if ch not in channels:
                channels.append(ch)

    target_phone = (request.target if request else None) or target
    target_overrides = {"whatsapp": target_phone} if target_phone else {}
    message = request.message if request else None

    try:
        return await broadcast_service.broadcast_multichannel(
            category=target_category,
            channels=channels,
            message=message,
            target_overrides=target_overrides,
        )
    except Exception as e:
        logger.error(f"WhatsApp broadcast controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================================
# 2. ✈️ TELEGRAM BROADCAST ENDPOINT
# =========================================================================

@router.post(
    "/telegram",
    summary="Broadcast news analysis to Telegram",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
)
async def broadcast_telegram(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[Literal["idx", "us", "macro", "btc", "xau"]] = Query(
        default=None, description="Optional category fallback"
    ),
    target: Optional[str] = Query(default=None, description="Optional target chat_id override"),
):
    """
    Dispatches market intelligence alert to configured Telegram channel or chat.
    Supports fan-out to other platforms via `also_broadcast_to`.
    """
    target_category = (request.category if request else None) or category or "idx"
    channels = ["telegram"]
    if request and request.also_broadcast_to:
        for ch in request.also_broadcast_to:
            if ch not in channels:
                channels.append(ch)

    target_chat = (request.target if request else None) or target
    target_overrides = {"telegram": target_chat} if target_chat else {}
    message = request.message if request else None

    try:
        return await broadcast_service.broadcast_multichannel(
            category=target_category,
            channels=channels,
            message=message,
            target_overrides=target_overrides,
        )
    except Exception as e:
        logger.error(f"Telegram broadcast controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================================
# 3. 🎮 DISCORD BROADCAST ENDPOINT
# =========================================================================

@router.post(
    "/discord",
    summary="Broadcast news analysis to Discord",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
)
async def broadcast_discord(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[Literal["idx", "us", "macro", "btc", "xau"]] = Query(
        default=None, description="Optional category fallback"
    ),
    target: Optional[str] = Query(default=None, description="Optional target webhook_url override"),
):
    """
    Dispatches market intelligence alert to Discord via incoming webhook URL.
    Auto-chunks content exceeding 2000 characters and adapts Markdown.
    Supports fan-out to other platforms via `also_broadcast_to`.
    """
    target_category = (request.category if request else None) or category or "idx"
    channels = ["discord"]
    if request and request.also_broadcast_to:
        for ch in request.also_broadcast_to:
            if ch not in channels:
                channels.append(ch)

    target_webhook = (request.target if request else None) or target
    target_overrides = {"discord": target_webhook} if target_webhook else {}
    message = request.message if request else None

    try:
        return await broadcast_service.broadcast_multichannel(
            category=target_category,
            channels=channels,
            message=message,
            target_overrides=target_overrides,
        )
    except Exception as e:
        logger.error(f"Discord broadcast controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================================
# 4. 🌐 WEBSITE FEED BROADCAST ENDPOINT (JSON SCHEMA FOR FRONTEND)
# =========================================================================

@router.post(
    "/website",
    summary="Publish news analysis to website feed",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
)
async def broadcast_website(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[Literal["idx", "us", "macro", "btc", "xau"]] = Query(
        default=None, description="Optional category fallback if request body is omitted"
    ),
):
    """
    Publishes structured alert directly into the website broadcast feed store and Redis cache.
    Next.js frontend and Connect Dashboard can ingest this feed with strong Pydantic typing.
    Supports fan-out to other platforms via `also_broadcast_to`.
    """
    target_category = (request.category if request else None) or category or "idx"
    channels = ["website"]
    message = request.message if request else None
    if request and request.also_broadcast_to:
        for ch in request.also_broadcast_to:
            if ch not in channels:
                channels.append(ch)

    try:
        return await broadcast_service.broadcast_multichannel(
            category=target_category,
            channels=channels,
            message=message,
        )
    except Exception as e:
        logger.error(f"Website broadcast controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/website",
    summary="Get recent website broadcast feed items with strict JSON schema",
    response_model=WebsiteFeedListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_website_broadcast_feed(
    category: Optional[Literal["idx", "us", "macro", "btc", "xau"]] = Query(
        default=None, description="Optional category filter"
    ),
    limit: int = Query(default=20, ge=1, le=100, description="Max feed items to return"),
):
    """
    Returns latest structured broadcast items for the website frontend / Connect Dashboard.
    """
    items = await broadcast_service.get_website_feed(category=category, limit=limit)
    return WebsiteFeedListResponse(
        total=len(items),
        category=category,
        items=items,
    )


# =========================================================================
# 5. 🚀 UNIFIED MULTI-CHANNEL BROADCAST GATEWAY
# =========================================================================

@router.post(
    "",
    summary="Unified multi-channel news analysis broadcast gateway",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
)
@router.post(
    "/multi",
    summary="Alias for Unified Multi-Channel Broadcast Gateway",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
)
async def broadcast_multichannel(request: MultiChannelBroadcastRequest):
    """
    Dispatches alerts to all specified platforms in parallel within a single API call.
    Default targets: WhatsApp, Telegram, Discord, and Website feed simultaneously.
    """
    try:
        return await broadcast_service.broadcast_multichannel(
            category=request.category,
            channels=request.channels,
            message=request.message,
            target_overrides=request.target_overrides,
        )
    except Exception as e:
        logger.error(f"Multi-channel broadcast controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

