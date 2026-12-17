"""
routers/broadcast.py — Dedicated Multi-Platform & Multi-Channel Broadcast Controller.
Exposes endpoints for WhatsApp, Telegram, Discord, and Website Feeds,
plus a unified multi-channel dispatch endpoint.
Strictly conforms to Controller-Service pattern: zero business logic in routes.
"""

from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse

from app.config import get_settings
from app.schemas.response_schema import COMMON_ERROR_RESPONSES
from app.schemas.broadcast_schema import (
    BroadcastConfigResponse,
    BroadcastResponse,
    BroadcastWebsiteFeedItem,
    MultiChannelBroadcastRequest,
    PlatformBroadcastRequest,
    UpdateBroadcastConfigRequest,
    WebsiteFeedListResponse,
)
from app.services.auth_service import require_admin_or_api_secret
from app.services.broadcast_service import BroadcastService
from app.services.waha import WAHAClient
from app.utils.logger import get_logger

logger = get_logger("routers.broadcast")
settings = get_settings()

router = APIRouter(prefix="/api/v1/broadcast", tags=["Broadcast & Multi-Channel Alerting"])
broadcast_service = BroadcastService()
waha_client = WAHAClient()



# 1. 📲 WHATSAPP BROADCAST ENDPOINT

@router.post(
    "/whatsapp",
    summary="Broadcast market intelligence alert to WhatsApp",
    response_model=BroadcastResponse,
    responses=COMMON_ERROR_RESPONSES,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def broadcast_whatsapp(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[str] = Query(
        default=None, description="Market category (idx, us, macro, btc, xau, commodity, announcements, news_trading, mindset, mindset_macro)"
    ),
    target: Optional[str] = Query(default=None, description="Optional target WhatsApp phone or group JID override"),
):
    """
    Dispatch formatted market or investor mindset alerts to WhatsApp via WAHA.

    **Data Source & Caching:** Live subagent/sector intelligence or AI synthesis via LLMFactory.
    **Notes:** Supports `target` override for single-recipient testing and `also_broadcast_to` fan-out.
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


@router.post(
    "/mindset",
    summary="Broadcast AI mindset or weekly macro summary",
    response_model=BroadcastResponse,
    responses=COMMON_ERROR_RESPONSES,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def broadcast_mindset_community(
    mode: Literal["mindset", "mindset_macro"] = Query(
        default="mindset",
        description="Content mode: 'mindset' for market-aligned mindset or 'mindset_macro' for Sunday macro summary + quote",
    ),
    target: Optional[str] = Query(
        default=None,
        description="Optional WhatsApp phone or group JID override (defaults to General Group Ternak Investasi Community)",
    ),
):
    """
    Generate dynamic Indonesian mindset or macro summary copy using live IDX/US market regimes and send via WAHA.

    **Data Source & Caching:** Live subagent context from HermesService synthesized via LLMFactory without static fallback copy.
    **Notes:** Defaults to General Group `120363430810440986@g.us`; pass `target` for direct sandbox testing.
    """
    target_overrides = {"whatsapp": target} if target else {}
    try:
        return await broadcast_service.broadcast_multichannel(
            category=mode,
            channels=["whatsapp"],
            target_overrides=target_overrides,
        )
    except Exception as e:
        logger.error(f"Mindset community broadcast controller error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# 2. ✈️ TELEGRAM BROADCAST ENDPOINT

@router.post(
    "/telegram",
    summary="Broadcast news analysis to Telegram",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def broadcast_telegram(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[str] = Query(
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


# 3. 🎮 DISCORD BROADCAST ENDPOINT

@router.post(
    "/discord",
    summary="Broadcast news analysis to Discord",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def broadcast_discord(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[str] = Query(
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


# 4. 🌐 WEBSITE FEED BROADCAST ENDPOINT (JSON SCHEMA FOR FRONTEND)

@router.post(
    "/website",
    summary="Publish news analysis to website feed",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def broadcast_website(
    request: Optional[PlatformBroadcastRequest] = Body(default=None),
    category: Optional[str] = Query(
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
    category: Optional[str] = Query(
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


# Unified multi-channel broadcast gateway

@router.post(
    "",
    summary="Unified multi-channel news analysis broadcast gateway",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
@router.post(
    "/multi",
    summary="Alias for Unified Multi-Channel Broadcast Gateway",
    response_model=BroadcastResponse,
    status_code=status.HTTP_200_OK,
    include_in_schema=False,
    dependencies=[Depends(require_admin_or_api_secret)],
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


# 6. ⚙️ DYNAMIC ROUTING CONFIGURATION & VISUAL QR DASHBOARD

@router.get(
    "/config",
    summary="Get active multi-channel broadcast routing config, WAHA status & discovered chats",
    response_model=BroadcastConfigResponse,
    status_code=status.HTTP_200_OK,
)
async def get_broadcast_config():
    """
    Returns active routing configuration, WhatsApp linking state, and discovered WhatsApp group IDs.
    """
    active_session = settings.WAHA_SESSION
    status_data = await waha_client.get_session_status(active_session)
    chats = await waha_client.get_chats(active_session)
    current_config = await broadcast_service.get_active_channels_config()
    return BroadcastConfigResponse(
        status="success",
        waha_session=active_session,
        waha_status=status_data,
        discovered_chats=chats,
        channels_config=current_config,
    )


@router.post(
    "/config",
    summary="Update and persist multi-channel broadcast routing config (dynamic reload without restart)",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def update_broadcast_config(request: UpdateBroadcastConfigRequest):
    """
    Persists new channel routing configuration to Redis, disk cache, and in-memory routing table.
    Enables instant routing changes without restarting the backend.
    """
    success = await broadcast_service.save_channels_config(request.channels_config)
    return {
        "status": "success" if success else "failed",
        "message": "Broadcast multi-channel configuration updated and persisted successfully.",
        "categories_configured": list(request.channels_config.keys()),
    }


@router.get(
    "/config/view",
    response_class=HTMLResponse,
    summary="Visual Multi-Channel Broadcast Configurator & WhatsApp QR Scanner Dashboard",
    status_code=status.HTTP_200_OK,
)
async def view_broadcast_config_dashboard():
    """
    Interactive web UI to:
    1. Scan WhatsApp QR Code live or check connection state.
    2. Inspect discovered WhatsApp groups (with 1-click copy).
    3. Configure multi-target broadcast destinations for XAU, Commodity, Crypto, IDX, US, etc.
    4. Save configuration dynamically without restarting backend.
    """
    active_session = settings.WAHA_SESSION
    qr_data = await waha_client.get_session_qr(session_id=active_session)
    is_connected = qr_data.get("connected", False)
    state = qr_data.get("state", "UNKNOWN")
    img_url = qr_data.get("qr_image_url")
    chats = await waha_client.get_chats(active_session)
    config = await broadcast_service.get_active_channels_config()

    import json
    config_json_str = json.dumps(config, indent=2)

    # Build group pills
    group_pills = ""
    for c in chats:
        cid = c.get("id", "")
        cname = c.get("name") or cid
        is_g = c.get("isGroup", False)
        badge_style = "background: #1e3a8a; color: #93c5fd;" if is_g else "background: #374151; color: #d1d5db;"
        group_pills += f"""
        <div style="display: flex; align-items: center; justify-content: space-between; padding: 8px 12px; margin-bottom: 6px; background: #0f172a; border-radius: 8px; border: 1px solid #334155;">
            <div>
                <span style="font-size: 11px; padding: 2px 6px; border-radius: 4px; {badge_style} margin-right: 6px;">{'GRUP' if is_g else 'CHAT'}</span>
                <strong style="color: #f8fafc; font-size: 13px;">{cname}</strong>
                <div style="color: #94a3b8; font-size: 11px; font-family: monospace;">{cid}</div>
            </div>
            <button onclick="copyToClipboard('{cid}')" style="background: #2563eb; color: #fff; border: none; padding: 4px 8px; border-radius: 6px; font-size: 11px; cursor: pointer;">📋 Salin ID</button>
        </div>
        """
    if not group_pills:
        group_pills = "<p style='color: #94a3b8; font-size: 13px;'>Belum ada grup yang terdeteksi. Pastikan WhatsApp sudah terhubung (WORKING).</p>"

    categories_metadata = [
        {"key": "xau", "name": "🟡 Emas Fisik & Logam Mulia (XAU)", "desc": "Spot XAU/USD, TIPS 10Y real yield, devisa emas bank sentral, AISC mining floor"},
        {"key": "commodity", "name": "🌾 Komoditas Fisik Global (Commodity)", "desc": "Briefing 12 komoditas fisik, Top 1 Pick, The Fed & DXY (Terisolasi dari Ternak Investasi)"},
        {"key": "crypto", "name": "🪙 Crypto Intelligence & WhaleAlpha (BTC)", "desc": "Siklus Halving ke-4, ETF Spot Wall Street, radar institusi & sinyal swap whale >= $100k"},
        {"key": "idx", "name": "🇮🇩 Saham Domestik BEI (IDX)", "desc": "Top momentum sektor BEI, kepemilikan konglomerat, Piotroski F-Score & Altman Z-Score"},
        {"key": "us", "name": "🇺🇸 Wall Street & S&P 500 (US)", "desc": "Rotasi sektor Wall Street, forward P/E, PEG ratio, Buffett Moat & Lynch GARP"},
        {"key": "macro", "name": "🧭 Ternak Investasi News (Macro)", "desc": "Komunitas Ternak Investasi: Morning briefing & kalender katalis sepekan"},
    ]

    form_rows_html = ""
    for cat_meta in categories_metadata:
        ckey = cat_meta["key"]
        cdata = config.get(ckey, {})
        wa_val = ", ".join(cdata.get("whatsapp", [])) if isinstance(cdata.get("whatsapp"), list) else str(cdata.get("whatsapp", ""))
        tg_val = ", ".join(cdata.get("telegram", [])) if isinstance(cdata.get("telegram"), list) else str(cdata.get("telegram", ""))
        dc_val = ", ".join(cdata.get("discord", [])) if isinstance(cdata.get("discord"), list) else str(cdata.get("discord", ""))

        form_rows_html += f"""
        <div class="category-card" data-category="{ckey}">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <h3 style="margin: 0; font-size: 15px; color: #38bdf8;">{cat_meta['name']}</h3>
                <button type="button" onclick="testBroadcast('{ckey}')" class="btn-test">🚀 Test Send</button>
            </div>
            <p style="color: #94a3b8; font-size: 12px; margin-top: 0; margin-bottom: 12px;">{cat_meta['desc']}</p>
            
            <div class="input-group">
                <label>📱 WhatsApp Targets (Mendukung Multi-Grup / Chat ID, pisahkan dengan koma):</label>
                <input type="text" id="wa_{ckey}" value="{wa_val}" placeholder="120363xxxxxx@g.us, 120363yyyyyy@g.us, 628123456789@c.us">
            </div>
            <div class="input-grid">
                <div class="input-group">
                    <label>✈️ Telegram Chat / Channel IDs:</label>
                    <input type="text" id="tg_{ckey}" value="{tg_val}" placeholder="-1001234567890, @channel_name">
                </div>
                <div class="input-group">
                    <label>🎮 Discord Webhook URLs:</label>
                    <input type="text" id="dc_{ckey}" value="{dc_val}" placeholder="https://discord.com/api/webhooks/...">
                </div>
            </div>
        </div>
        """

    content_html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>IDX-Intel AI — Multi-Channel Broadcast & Device Manager</title>
    {'' if is_connected else '<meta http-equiv="refresh" content="6">'}
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background: #0b1120;
            color: #f8fafc;
            margin: 0;
            padding: 24px;
        }}
        .container {{
            max-width: 1100px;
            margin: 0 auto;
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #1e293b;
            padding-bottom: 16px;
            margin-bottom: 24px;
        }}
        .header h1 {{ margin: 0; font-size: 24px; color: #f8fafc; display: flex; align-items: center; gap: 10px; }}
        .top-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 28px;
        }}
        @media (max-width: 860px) {{
            .top-grid {{ grid-template-columns: 1fr; }}
        }}
        .panel {{
            background: #1e293b;
            border-radius: 14px;
            padding: 20px;
            border: 1px solid #334155;
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.4);
        }}
        .badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: 600;
        }}
        .badge-working {{ background: #065f46; color: #34d399; }}
        .badge-scan {{ background: #854d0e; color: #fde047; }}
        .qr-frame {{
            background: #ffffff;
            padding: 12px;
            border-radius: 10px;
            display: inline-block;
            margin: 12px 0;
        }}
        .qr-frame img {{
            display: block;
            width: 200px;
            height: 200px;
        }}
        .category-card {{
            background: #0f172a;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 16px;
            margin-bottom: 16px;
        }}
        .input-group {{
            margin-bottom: 10px;
        }}
        .input-group label {{
            display: block;
            font-size: 12px;
            font-weight: 500;
            color: #cbd5e1;
            margin-bottom: 4px;
        }}
        .input-group input {{
            width: 100%;
            background: #1e293b;
            border: 1px solid #475569;
            color: #f8fafc;
            padding: 8px 12px;
            border-radius: 6px;
            font-size: 13px;
        }}
        .input-group input:focus {{
            outline: none;
            border-color: #38bdf8;
        }}
        .input-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }}
        @media (max-width: 640px) {{
            .input-grid {{ grid-template-columns: 1fr; }}
        }}
        .btn-primary {{
            background: #0284c7;
            color: #ffffff;
            border: none;
            padding: 12px 24px;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            transition: background 0.2s;
        }}
        .btn-primary:hover {{ background: #0369a1; }}
        .btn-test {{
            background: #334155;
            color: #38bdf8;
            border: 1px solid #0284c7;
            padding: 4px 10px;
            border-radius: 6px;
            font-size: 12px;
            font-weight: 500;
            cursor: pointer;
        }}
        .btn-test:hover {{ background: #0284c7; color: #fff; }}
        .toast {{
            display: none;
            position: fixed;
            bottom: 24px;
            right: 24px;
            background: #065f46;
            color: #34d399;
            padding: 14px 20px;
            border-radius: 8px;
            font-weight: 500;
            font-size: 14px;
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.5);
            z-index: 999;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>🌐 Multi-Channel Broadcast & Device Manager</h1>
                <p style="color: #94a3b8; font-size: 13px; margin: 4px 0 0 0;">Kelola tautan WhatsApp Web & perutean broadcast multi-grup (XAU, Komoditas, Crypto, IDX, US) secara real-time tanpa restart.</p>
            </div>
            <div>
                <a href="/docs" target="_blank" style="color: #38bdf8; font-size: 13px; text-decoration: none;">📖 API Docs (Swagger) &rarr;</a>
            </div>
        </div>

        <div class="top-grid">
            <!-- PANEL 1: WHATSAPP WEB QR -->
            <div class="panel">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                    <h2 style="font-size: 16px; margin: 0; color: #f8fafc;">📱 WhatsApp Device (WAHA)</h2>
                    {f'<span class="badge badge-working">✅ WORKING</span>' if is_connected else f'<span class="badge badge-scan">⏳ SCAN QR</span>'}
                </div>
                <p style="color: #94a3b8; font-size: 12px; margin: 0 0 12px 0;">Sesi: <strong>{active_session}</strong></p>

                {f'''
                <div style="text-align: center; padding: 20px 0;">
                    <p style="color: #34d399; font-size: 15px; font-weight: 600; margin: 0 0 4px 0;">WhatsApp Sudah Terhubung & Siap Siar!</p>
                    <p style="color: #94a3b8; font-size: 12px;">Pesan alert otomatis dapat dikirim ke seluruh grup.</p>
                </div>
                ''' if is_connected else (f'''
                <div style="text-align: center;">
                    <div class="qr-frame">
                        <img src="{img_url}" alt="WhatsApp QR Code">
                    </div>
                    <p style="font-size: 12px; color: #fde047; margin: 4px 0;">Buka WhatsApp di HP &gt; Perangkat Tertaut &gt; Pindai QR di atas.</p>
                    <p style="font-size: 11px; color: #64748b;">Halaman otomatis refresh setiap 6 detik.</p>
                </div>
                ''' if img_url else '''
                <div style="text-align: center; padding: 30px 0;">
                    <p style="color: #fbbf24; font-size: 13px;">Sedang memuat QR code dari WAHA... Tunggu beberapa detik.</p>
                </div>
                ''')}
                <div style="text-align: center; margin-top: 10px;">
                    <button onclick="location.reload()" style="background: #334155; color: #f8fafc; border: none; padding: 6px 14px; border-radius: 6px; font-size: 12px; cursor: pointer;">🔄 Refresh Status</button>
                </div>
            </div>

            <!-- PANEL 2: DISCOVERED WHATSAPP GROUPS -->
            <div class="panel">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                    <h2 style="font-size: 16px; margin: 0; color: #f8fafc;">📋 Grup WhatsApp Aktif ({len(chats)})</h2>
                    <span style="font-size: 11px; color: #94a3b8;">1-Click Salin ID</span>
                </div>
                <p style="color: #94a3b8; font-size: 12px; margin: 0 0 12px 0;">Salin ID grup di bawah dan masukkan ke kolom target kategori yang diinginkan:</p>
                <div style="max-height: 250px; overflow-y: auto; padding-right: 4px;">
                    {group_pills}
                </div>
            </div>
        </div>

        <!-- PANEL 3: MULTI-CHANNEL CONFIGURATION FORM -->
        <div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px;">
                <div>
                    <h2 style="font-size: 18px; margin: 0 0 4px 0; color: #f8fafc;">⚙️ Perutean Multi-Channel & Multi-Target per Kategori</h2>
                    <p style="color: #94a3b8; font-size: 12px; margin: 0;">Mendukung multiple target sekaligus (pisahkan dengan tanda koma). Perubahan langsung aktif seketika tanpa restart backend.</p>
                </div>
            </div>

            <form id="configForm">
                {form_rows_html}

                <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 20px; border-top: 1px solid #334155; padding-top: 16px;">
                    <button type="button" onclick="showRawJson()" style="background: #1e293b; color: #94a3b8; border: 1px solid #475569; padding: 10px 16px; border-radius: 8px; font-size: 13px; cursor: pointer;">📄 Lihat Raw JSON</button>
                    <button type="button" onclick="saveConfiguration()" class="btn-primary">💾 Simpan Semua Konfigurasi</button>
                </div>
            </form>
        </div>
    </div>

    <div id="toast" class="toast">✅ Konfigurasi broadcast berhasil disimpan &amp; langsung aktif!</div>

    <script>
        function copyToClipboard(text) {{
            navigator.clipboard.writeText(text).then(() => {{
                alert('Tersalin ke clipboard: ' + text);
            }});
        }}

        async function saveConfiguration() {{
            const categories = ['xau', 'commodity', 'crypto', 'idx', 'us', 'macro'];
            const payload = {{ channels_config: {{}} }};

            categories.forEach(cat => {{
                const wa = document.getElementById('wa_' + cat).value;
                const tg = document.getElementById('tg_' + cat).value;
                const dc = document.getElementById('dc_' + cat).value;

                payload.channels_config[cat] = {{
                    whatsapp: wa.split(',').map(s => s.trim()).filter(Boolean),
                    telegram: tg.split(',').map(s => s.trim()).filter(Boolean),
                    discord: dc.split(',').map(s => s.trim()).filter(Boolean)
                }};
            }});

            try {{
                const res = await fetch('/api/v1/broadcast/config', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify(payload)
                }});
                const data = await res.json();
                if (data.status === 'success') {{
                    const toast = document.getElementById('toast');
                    toast.style.display = 'block';
                    setTimeout(() => {{ toast.style.display = 'none'; }}, 3000);
                }} else {{
                    alert('Gagal menyimpan: ' + (data.message || 'Unknown error'));
                }}
            }} catch (err) {{
                alert('Terjadi kesalahan jaringan: ' + err);
            }}
        }}

        async function testBroadcast(category) {{
            const btn = event.target;
            const originalText = btn.innerText;
            btn.innerText = '⏳ Mengirim...';
            btn.disabled = true;

            try {{
                let endpoint = '/api/v1/broadcast';
                let body = {{
                    category: category,
                    channels: ['whatsapp', 'telegram', 'discord', 'website']
                }};

                if (category === 'xau') {{
                    endpoint = '/api/v1/xau/broadcast';
                }} else if (category === 'commodity') {{
                    endpoint = '/api/v1/macro/commodities/broadcast';
                }}

                const res = await fetch(endpoint, {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: endpoint === '/api/v1/broadcast' ? JSON.stringify(body) : null
                }});
                const result = await res.json();
                alert('Hasil Siaran [' + category.toUpperCase() + ']: Status ' + result.status + '\\nTarget: ' + JSON.stringify(result.platforms_dispatched || {{}}));
            }} catch (err) {{
                alert('Gagal mengirim test broadcast: ' + err);
            }} finally {{
                btn.innerText = originalText;
                btn.disabled = false;
            }}
        }}

        function showRawJson() {{
            const categories = ['xau', 'commodity', 'crypto', 'idx', 'us', 'macro'];
            const payload = {{}};
            categories.forEach(cat => {{
                const wa = document.getElementById('wa_' + cat).value;
                const tg = document.getElementById('tg_' + cat).value;
                const dc = document.getElementById('dc_' + cat).value;
                payload[cat] = {{
                    whatsapp: wa.split(',').map(s => s.trim()).filter(Boolean),
                    telegram: tg.split(',').map(s => s.trim()).filter(Boolean),
                    discord: dc.split(',').map(s => s.trim()).filter(Boolean)
                }};
            }});
            alert('BROADCAST_CHANNELS_CONFIG:\\n\\n' + JSON.stringify(payload, null, 2));
        }}
    </script>
</body>
</html>
"""
    return HTMLResponse(content=content_html)


