"""
waha.py — Controller for WAHA (WhatsApp HTTP API) Device Linking & Multi-Session QR Code.
Enables end users to scan QR codes and check session statuses directly from frontend UI.
Follows Controller-Service pattern: controllers have zero business logic.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from app.config import get_settings
from app.schemas.waha_schema import WAHASendTextRequest
from app.services.auth_service import require_admin_or_api_secret
from app.services.waha import WAHAClient
from app.utils.logger import get_logger

logger = get_logger("routers.waha")
settings = get_settings()

router = APIRouter(prefix="/api/v1/waha", tags=["WhatsApp HTTP API (WAHA) Controller"])
waha_client = WAHAClient()


@router.get(
    "/qr",
    summary="Get WhatsApp QR Code data URI for scanning (Multi-Session & Multi-User)",
    status_code=status.HTTP_200_OK,
)
async def get_waha_qr_code(session_id: Optional[str] = Query(default=None, description="WAHA session identifier (defaults to configured session)")):
    """
    Returns real-time QR code data URI for WhatsApp Web device connection.
    Users can scan this directly from WhatsApp > Linked Devices (Perangkat Tertaut).
    """
    target = session_id or settings.WAHA_SESSION
    return await waha_client.get_session_qr(session_id=target)


@router.get(
    "/qr/view",
    response_class=HTMLResponse,
    summary="Visual WhatsApp QR Code Scanner Page (Browser View)",
    status_code=status.HTTP_200_OK,
)
async def view_waha_qr_page(session_id: Optional[str] = Query(default=None, description="WAHA session identifier")):
    """
    Interactive HTML page displaying live WhatsApp QR Code with auto-refresh.
    Open directly in any web browser to link your phone's WhatsApp.
    """
    target = session_id or settings.WAHA_SESSION
    qr_data = await waha_client.get_session_qr(session_id=target)
    state = qr_data.get("state", "UNKNOWN")
    img_url = qr_data.get("qr_image_url")
    is_connected = qr_data.get("connected", False)

    content_html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AlterAI Market ID - Tautkan WhatsApp Web ({target})</title>
    {'' if is_connected else '<meta http-equiv="refresh" content="6">'}
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background: #0f172a;
            color: #f8fafc;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
            padding: 20px;
        }}
        .card {{
            background: #1e293b;
            border-radius: 16px;
            padding: 32px;
            max-width: 440px;
            width: 100%;
            text-align: center;
            box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.5), 0 8px 10px -6px rgba(0, 0, 0, 0.5);
            border: 1px solid #334155;
        }}
        .badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 16px;
        }}
        .badge-working {{ background: #065f46; color: #34d399; }}
        .badge-scan {{ background: #854d0e; color: #fde047; }}
        .badge-init {{ background: #374151; color: #9ca3af; }}
        .qr-frame {{
            background: #ffffff;
            padding: 16px;
            border-radius: 12px;
            display: inline-block;
            margin: 16px 0;
        }}
        .qr-frame img {{
            display: block;
            width: 260px;
            height: 260px;
        }}
        .steps {{
            text-align: left;
            font-size: 13px;
            line-height: 1.6;
            color: #cbd5e1;
            background: #0f172a;
            padding: 16px;
            border-radius: 8px;
            margin-top: 16px;
        }}
        .steps ol {{ margin: 0; padding-left: 20px; }}
        .btn {{
            display: inline-block;
            background: #2563eb;
            color: #ffffff;
            padding: 10px 20px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 500;
            font-size: 14px;
            margin-top: 16px;
        }}
        .btn:hover {{ background: #1d4ed8; }}
    </style>
</head>
<body>
    <div class="card">
        <h2>📱 Tautkan WhatsApp Web</h2>
        <p style="color: #94a3b8; font-size: 14px; margin-top: -8px;">Sesi: <strong>{target}</strong></p>
        
        {f'<span class="badge badge-working">✅ STATUS: TERHUBUNG ({state})</span>' if is_connected else f'<span class="badge badge-scan">⏳ STATUS: MENUNGGU SCAN ({state})</span>'}

        {f'''
        <div style="padding: 24px 0;">
            <p style="color: #34d399; font-size: 16px; font-weight: 500;">Perangkat WhatsApp sudah aktif dan siap mengirim alert!</p>
            <p style="color: #94a3b8; font-size: 13px;">Nomor/Akun: {qr_data.get('me', {}).get('id', 'Ternak-Automation') if qr_data.get('me') else 'Aktif'}</p>
        </div>
        ''' if is_connected else (f'''
        <div class="qr-frame">
            <img src="{img_url}" alt="WhatsApp QR Code">
        </div>
        <p style="font-size: 12px; color: #94a3b8;">Halaman otomatis me-refresh setiap 6 detik.</p>
        <div class="steps">
            <strong>Cara Menghubungkan:</strong>
            <ol>
                <li>Buka aplikasi WhatsApp di HP Anda</li>
                <li>Pilih Menu (titik 3 di Android) atau Pengaturan (iOS)</li>
                <li>Pilih <strong>Perangkat Tertaut</strong> > <strong>Tautkan Perangkat</strong></li>
                <li>Arahkan kamera HP ke kode QR di atas</li>
            </ol>
        </div>
        ''' if img_url else '''
        <div style="padding: 32px 0;">
            <p style="color: #fbbf24;">Sedang memuat QR code dari WAHA engine... Tunggu beberapa detik.</p>
        </div>
        ''')}

        <a href="javascript:location.reload();" class="btn">🔄 Refresh Status</a>
    </div>
</body>
</html>
"""
    return HTMLResponse(content=content_html)


@router.get(
    "/status",
    summary="Get WhatsApp session connection state (WORKING, SCAN_QR_CODE, STOPPED)",
    status_code=status.HTTP_200_OK,
)
async def get_waha_session_status(session_id: Optional[str] = Query(default=None, description="WAHA session identifier")):
    """
    Returns real-time connection status of the requested WhatsApp session.
    """
    target = session_id or settings.WAHA_SESSION
    return await waha_client.get_session_status(session_id=target)


@router.post(
    "/start",
    summary="Start or revive a WAHA WhatsApp session",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def start_waha_session(session_id: Optional[str] = Query(default=None, description="WAHA session identifier")):
    """
    Pulls session out of STOPPED or FAILED state and begins connection handshake.
    """
    target = session_id or settings.WAHA_SESSION
    return await waha_client.start_session(session_id=target)


@router.post(
    "/restart",
    summary="Restart a WAHA WhatsApp session",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def restart_waha_session(session_id: Optional[str] = Query(default=None, description="WAHA session identifier")):
    """
    Forces session restart and re-initialization.
    """
    target = session_id or settings.WAHA_SESSION
    return await waha_client.restart_session(session_id=target)


@router.post(
    "/stop",
    summary="Stop a WAHA WhatsApp session",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def stop_waha_session(session_id: Optional[str] = Query(default=None, description="WAHA session identifier")):
    """
    Safely stops an active WAHA WhatsApp session.
    """
    target = session_id or settings.WAHA_SESSION
    return await waha_client.stop_session(session_id=target)


@router.get(
    "/chats",
    summary="List active WhatsApp chats and groups (Discover Group IDs for .env)",
    status_code=status.HTTP_200_OK,
)
async def get_waha_chats(session_id: Optional[str] = Query(default=None, description="WAHA session identifier")):
    """
    Returns list of active WhatsApp chats and groups for the linked session.
    Allows easy retrieval of group IDs (e.g. 120363xxxxxx@g.us) to set BROADCAST_CHAT_ID_CRYPTO in .env.
    """
    target = session_id or settings.WAHA_SESSION
    chats = await waha_client.get_chats(session_id=target)
    return {
        "status": "success",
        "session_id": target,
        "total": len(chats),
        "data": chats,
    }


@router.post(
    "/send-text",
    summary="Send outbound WhatsApp text message via WAHA",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin_or_api_secret)],
)
async def send_waha_text(request: WAHASendTextRequest):
    """
    Sends outbound WhatsApp message directly via WAHAClient.
    Auto-normalizes group JID (120363* -> 120363*@g.us).
    """
    success = await waha_client.send_text(
        chat_id=request.chatId,
        text=request.text,
        session_id=request.session if request.session != "default" else None,
    )
    if not success:
        return {"success": False, "status": "failed", "detail": "WAHA dispatch rejected or session not WORKING"}
    return {"success": True, "status": "sent", "chatId": request.chatId}


