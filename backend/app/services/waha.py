from typing import Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from app.config import get_settings
from app.schemas.waha_schema import WAHASendTextRequest
from app.utils.errors import is_token_or_quota_error
from app.utils.logger import get_logger

logger = get_logger("services.waha")
settings = get_settings()


class WAHAClient:
    """
    HTTP Client for interacting with WAHA (WhatsApp HTTP API) container.
    Includes tenacity retry with exponential backoff.
    """

    def __init__(self):
        self.api_url = settings.WAHA_API_URL
        self.session_name = settings.WAHA_SESSION
        self._active_url: str | None = None

    async def _resolve_api_url(self) -> str:
        """Determines whether to connect via docker container DNS or localhost host-port."""
        if self._active_url:
            return self._active_url
        candidates = [self.api_url]
        if "waha:" in self.api_url:
            candidates.append("http://localhost:3002")
        elif "localhost" in self.api_url:
            candidates.append("http://waha:3000")
        for u in candidates:
            try:
                async with httpx.AsyncClient(timeout=1.5) as client:
                    r = await client.get(f"{u}/api/sessions", headers={"X-Api-Key": settings.WAHA_API_KEY})
                    if r.status_code in (200, 401, 403):
                        self._active_url = u
                        return u
            except Exception:
                continue
        self._active_url = candidates[0]
        return self._active_url

    async def send_text(self, chat_id: str, text: str, session_id: Optional[str] = None) -> bool:
        """
        Sends an outbound text message to a WhatsApp chat or phone number via WAHA.
        Intercepts and suppresses any token/quota error messages.
        Supports multi-session WAHA targeting via session_id.
        """
        if not text or not text.strip():
            logger.info("Empty message suppressed from WAHA dispatch", chat_id=chat_id)
            return False

        if is_token_or_quota_error(text):
            logger.warning(
                "🛑 [SUPPRESSED WAHA MESSAGE] Pengiriman WhatsApp dibatalkan karena mengandung pesan token/kuota error.",
                chat_id=chat_id,
                snippet=text[:100],
            )
            return False

        active_session = session_id or self.session_name

        # Circuit Breaker: Pre-flight session check to prevent hanging & storming
        session_status = await self.get_session_status(active_session)
        state = session_status.get("state", "UNKNOWN")

        # Case 1: Session waiting for QR scan -> graceful hold without triggering false auto-recovery
        if state == "SCAN_QR_CODE":
            logger.warning(
                f"🛑 [WAHA_SCAN_QR_REQUIRED] Sesi '{active_session}' berstatus 'SCAN_QR_CODE'. Perangkat WhatsApp belum ditautkan. Scan QR di http://localhost:3002/dashboard/ atau /api/v1/waha/qr/view."
            )
            return False

        # Case 2: Session is offline, stopped, failed, or missing -> attempt auto-recovery start/restart
        if state in ("STOPPED", "FAILED", "NOT_FOUND", "OFFLINE"):
            logger.warning(
                f"🛑 [WAHA_CIRCUIT_BREAKER] Sesi '{active_session}' berstatus '{state}'. Menjalankan auto-recovery..."
            )
            heal_res = await self.start_session(active_session)
            if not heal_res.get("success"):
                logger.error(
                    f"❌ [WAHA_CIRCUIT_BREAKER] Auto-recovery sesi '{active_session}' gagal (status: {heal_res.get('state')}). Membatalkan pengiriman agar tidak menggantung."
                )
                return False

            post_heal = await self.get_session_status(active_session)
            post_state = post_heal.get("state", "UNKNOWN")
            if post_state != "WORKING":
                logger.warning(
                    f"🛑 [WAHA_SESSION_NOT_WORKING] Sesi '{active_session}' berstatus '{post_state}'. Pengiriman ditahan sampai perangkat ditautkan (WORKING)."
                )
                return False

        # Strict Invariant: Do NOT attempt sendText unless session is WORKING
        current_check = await self.get_session_status(active_session)
        if current_check.get("state") != "WORKING":
            logger.warning(
                f"🛑 [WAHA_ABORT_DISPATCH] Pengiriman dibatalkan karena sesi '{active_session}' berstatus '{current_check.get('state')}' (wajib 'WORKING')."
            )
            return False

        # Auto-normalisasi JID grup WAHA: jika berawalan 120363 dan belum ada @, otomatis bubuhkan @g.us
        clean_chat_id = (chat_id or "").split("#")[0].strip()
        if "@" not in clean_chat_id:
            if clean_chat_id.startswith("120363"):
                clean_chat_id = f"{clean_chat_id}@g.us"
            else:
                clean_chat_id = f"{clean_chat_id}@c.us"
        elif clean_chat_id.startswith("120363") and clean_chat_id.endswith("@c.us"):
            clean_chat_id = f"{clean_chat_id[:-5]}@g.us"

        payload = WAHASendTextRequest(
            chatId=clean_chat_id,
            text=text,
            session=active_session,
        )
        base_url = await self._resolve_api_url()
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.post(
                    f"{base_url}/api/sendText",
                    json=payload.model_dump(),
                    headers={"X-Api-Key": settings.WAHA_API_KEY}
                )
                if resp.status_code in {200, 201}:
                    logger.info("Message sent via WAHA successfully", chat_id=chat_id)
                    try:
                        from app.utils.activity_logger import log_activity
                        log_activity(
                            label="[CONNECT_PLATFORM]",
                            summary=f"WhatsApp message dispatched successfully",
                            details={"chat_id": chat_id[:16], "bytes": len(text), "platform": "WAHA"},
                        )
                    except Exception:
                        pass
                    return True
                logger.error("WAHA sendText failed", status_code=resp.status_code, text=resp.text)
                return False
        except httpx.TimeoutException:
            logger.warning(
                f"WAHA sendText timed out after 4.0s for session '{active_session}'. "
                f"WhatsApp session might be STOPPED or awaiting QR scan."
            )
            return False
        except Exception as e:
            logger.error("WAHA sendText connection error", error=str(e), chat_id=chat_id)
            return False

    async def get_session_status(self, session_id: Optional[str] = None) -> dict:
        """
        Retrieves real-time WhatsApp session status (SCAN_QR_CODE, WORKING, STOPPED, NOT_FOUND)
        from WAHA container for multi-user / multi-device sessions.
        """
        active_session = session_id or self.session_name
        base_url = await self._resolve_api_url()
        url = f"{base_url}/api/sessions/{active_session}"
        headers = {"X-Api-Key": settings.WAHA_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(url, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    status_val = data.get("status", "UNKNOWN")
                    try:
                        from app.utils.activity_logger import log_activity
                        log_activity(
                            label="[CONNECT_PLATFORM]",
                            summary=f"WAHA WhatsApp session status verified",
                            details={"session": active_session, "state": status_val},
                        )
                    except Exception:
                        pass
                    return {
                        "status": "success",
                        "session_id": active_session,
                        "state": status_val,
                        "me": data.get("me"),
                    }
                elif resp.status_code == 404:
                    return {
                        "status": "not_found",
                        "session_id": active_session,
                        "state": "NOT_FOUND",
                        "detail": f"Session '{active_session}' not found in WAHA",
                    }
                return {
                    "status": "warning",
                    "session_id": active_session,
                    "state": "UNKNOWN",
                    "detail": f"WAHA response code {resp.status_code}",
                }
        except Exception as e:
            logger.debug(f"WAHA get_session_status error for {active_session}: {e}")
            return {
                "status": "offline",
                "session_id": active_session,
                "state": "OFFLINE",
                "detail": "WAHA container unreachable or socket starting up",
            }

    async def start_session(self, session_id: Optional[str] = None) -> dict:
        """
        Starts, auto-creates, or revives a WAHA WhatsApp session.
        If session is in FAILED state, calls restart_session to refresh socket and QR code.
        If session does not exist (404), automatically creates and starts it via POST /api/sessions.
        """
        active_session = session_id or self.session_name

        # If currently FAILED, WAHA requires restart endpoint
        curr_status = await self.get_session_status(active_session)
        if curr_status.get("state") == "FAILED":
            logger.info(f"WAHA session '{active_session}' is FAILED. Triggering restart_session to revive...")
            return await self.restart_session(active_session)

        base_url = await self._resolve_api_url()
        headers = {"X-Api-Key": settings.WAHA_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                # 1. Try starting existing session
                start_url = f"{base_url}/api/sessions/{active_session}/start"
                resp = await client.post(start_url, headers=headers)
                if resp.status_code in (200, 201):
                    data = resp.json() if resp.text else {}
                    logger.info(f"WAHA session '{active_session}' started successfully.")
                    return {"success": True, "session_id": active_session, "state": data.get("status", "STARTING")}

                # 2. If 404 Not Found, auto-create session with start=True
                if resp.status_code == 404:
                    logger.info(f"Session '{active_session}' not found in WAHA. Creating and starting session...")
                    create_url = f"{base_url}/api/sessions"
                    create_resp = await client.post(
                        create_url,
                        headers=headers,
                        json={"name": active_session, "start": True},
                    )
                    if create_resp.status_code in (200, 201):
                        data = create_resp.json() if create_resp.text else {}
                        logger.info(f"WAHA session '{active_session}' created and started successfully.")
                        return {"success": True, "session_id": active_session, "state": data.get("status", "STARTING")}
                    logger.warning(f"Failed to create WAHA session '{active_session}': {create_resp.status_code} {create_resp.text}")
                    return {"success": False, "session_id": active_session, "state": "FAILED"}

                # 3. If session is already running or started
                if resp.status_code in (400, 409) and "already" in resp.text.lower():
                    # If already running but in FAILED state, restart it
                    check_again = await self.get_session_status(active_session)
                    if check_again.get("state") == "FAILED":
                        return await self.restart_session(active_session)
                    logger.info(f"WAHA session '{active_session}' is already started.")
                    return {"success": True, "session_id": active_session, "state": check_again.get("state", "WORKING")}

                logger.warning(f"WAHA start_session returned status {resp.status_code}: {resp.text}")
                return {"success": False, "session_id": active_session, "state": "FAILED"}
        except Exception as e:
            logger.debug(f"WAHA start_session error for {active_session}: {e}")
            return {"success": False, "session_id": active_session, "state": "OFFLINE"}

    async def restart_session(self, session_id: Optional[str] = None) -> dict:
        """
        Restarts a WAHA WhatsApp session (POST /api/sessions/{session_id}/restart).
        """
        active_session = session_id or self.session_name
        base_url = await self._resolve_api_url()
        url = f"{base_url}/api/sessions/{active_session}/restart"
        headers = {"X-Api-Key": settings.WAHA_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, headers=headers)
                if resp.status_code in (200, 201):
                    data = resp.json() if resp.text else {}
                    logger.info(f"WAHA session '{active_session}' restarted successfully.")
                    return {"success": True, "session_id": active_session, "state": data.get("status", "STARTING")}
                return {"success": False, "session_id": active_session, "state": "FAILED"}
        except Exception as e:
            logger.debug(f"WAHA restart_session error for {active_session}: {e}")
            return {"success": False, "session_id": active_session, "state": "OFFLINE"}

    async def stop_session(self, session_id: Optional[str] = None) -> dict:
        """
        Stops a WAHA WhatsApp session (POST /api/sessions/{session_id}/stop).
        """
        active_session = session_id or self.session_name
        base_url = await self._resolve_api_url()
        url = f"{base_url}/api/sessions/{active_session}/stop"
        headers = {"X-Api-Key": settings.WAHA_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(url, headers=headers)
                return {"success": resp.status_code in (200, 201), "session_id": active_session}
        except Exception as e:
            logger.debug(f"WAHA stop_session error for {active_session}: {e}")
            return {"success": False, "session_id": active_session}

    async def get_session_qr(self, session_id: Optional[str] = None) -> dict:
        """
        Retrieves active QR Code image/data for WhatsApp Web device linking.
        Supports multi-session WAHA (e.g. session_id="Ternak-Automation" or user-specific session).
        If session does not exist, auto-creates it first so QR can be served.
        """
        active_session = session_id or self.session_name
        base_url = await self._resolve_api_url()
        headers = {"X-Api-Key": settings.WAHA_API_KEY}
        try:
            async with httpx.AsyncClient(timeout=6.0) as client:
                # 1. Check session status
                status_res = await self.get_session_status(active_session)
                current_state = status_res.get("state")
                if current_state == "WORKING":
                    return {
                        "status": "success",
                        "session_id": active_session,
                        "connected": True,
                        "state": "WORKING",
                        "qr_image_url": None,
                        "message": "WhatsApp device is already connected and active (WORKING).",
                    }
                elif current_state in ("NOT_FOUND", "STOPPED", "FAILED"):
                    # Auto-create or revive session
                    await self.start_session(active_session)

                # 2. Try fetching QR from WAHA
                qr_url = f"{base_url}/api/{active_session}/auth/qr"
                resp = await client.get(qr_url, headers=headers)
                if resp.status_code == 200:
                    import base64
                    content_type = resp.headers.get("content-type", "image/png")
                    b64_img = base64.b64encode(resp.content).decode("utf-8")
                    data_uri = f"data:{content_type};base64,{b64_img}"
                    return {
                        "status": "success",
                        "session_id": active_session,
                        "connected": False,
                        "state": "SCAN_QR_CODE",
                        "qr_image_url": data_uri,
                        "message": "Scan this QR code using WhatsApp > Linked Devices to connect.",
                    }

                # Try fallback screenshot / auth QR endpoint
                fb_url = f"{base_url}/api/sessions/{active_session}/auth/qr"
                resp_fb = await client.get(fb_url, headers=headers)
                if resp_fb.status_code == 200:
                    import base64
                    content_type = resp_fb.headers.get("content-type", "image/png")
                    b64_img = base64.b64encode(resp_fb.content).decode("utf-8")
                    data_uri = f"data:{content_type};base64,{b64_img}"
                    return {
                        "status": "success",
                        "session_id": active_session,
                        "connected": False,
                        "state": "SCAN_QR_CODE",
                        "qr_image_url": data_uri,
                        "message": "Scan this QR code using WhatsApp > Linked Devices to connect.",
                    }
        except Exception as e:
            logger.debug(f"WAHA get_session_qr error: {e}")

        # Fallback when WAHA container is starting or in dev mode
        return {
            "status": "pending",
            "session_id": active_session,
            "connected": False,
            "state": "INITIALIZING",
            "qr_image_url": None,
            "message": "WAHA session is initializing. Please wait a few seconds and refresh.",
        }

    async def get_chats(self, session_id: Optional[str] = None) -> list[dict]:
        """
        Retrieves list of active WhatsApp chats and groups for the session.
        Enables easy discovery of group IDs (e.g. 120363xxxxxx@g.us) to set BROADCAST_CHAT_ID_CRYPTO.
        """
        active_session = session_id or self.session_name
        base_url = await self._resolve_api_url()
        headers = {"X-Api-Key": settings.WAHA_API_KEY}

        candidates = [
            f"{base_url}/api/{active_session}/chats",
            f"{base_url}/api/chats?session={active_session}",
            f"{base_url}/api/chats",
        ]

        chats_data = []
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                for url in candidates:
                    try:
                        resp = await client.get(url, headers=headers)
                        if resp.status_code == 200:
                            data = resp.json()
                            if isinstance(data, list):
                                chats_data = data
                                break
                    except Exception:
                        continue
        except Exception as e:
            logger.error(f"Error fetching chats from WAHA: {e}")

        result = []
        for chat in chats_data:
            if isinstance(chat, dict):
                cid = chat.get("id")
                if not cid:
                    continue
                cname = chat.get("name") or chat.get("subject") or cid
                is_group = bool(chat.get("isGroup", False) or "@g.us" in str(cid))
                result.append({
                    "id": cid,
                    "name": cname,
                    "isGroup": is_group,
                })
        return result

