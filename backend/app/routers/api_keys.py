from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from app.services.api_key_service import ApiKeyService
from app.services.auth_service import extract_client_ip, get_optional_account
from app.utils.logger import get_logger

logger = get_logger("routers.api_keys")
router = APIRouter(prefix="/api/v1/developer", tags=["Developer API Keys"])
api_key_service = ApiKeyService()


class CreateApiKeyRequest(BaseModel):
    name: str = Field(
        default="Public Developer App",
        min_length=2,
        max_length=80,
        description="Human-readable label for your integration or script",
    )


def _extract_client_ip(request: Request) -> str:
    return extract_client_ip(request)


def extract_api_token(
    authorization: str | None = None,
    x_api_key: str | None = None,
) -> str | None:
    if x_api_key and x_api_key.strip():
        return x_api_key.strip()
    if authorization:
        parts = authorization.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
            return parts[1].strip()
    return None


@router.post(
    "/keys",
    summary="Create a new public API key (shown once)",
    status_code=status.HTTP_201_CREATED,
)
async def create_developer_api_key(body: CreateApiKeyRequest, request: Request):
    """Issue a cryptographically random `idx_live_...` API key stored as a SHA-256 hash."""
    client_ip = _extract_client_ip(request)
    try:
        created = await api_key_service.create_key(name=body.name, client_ip=client_ip)
        return {"status": "created", "key": created}
    except ValueError as rate_exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(rate_exc),
        )
    except Exception as exc:
        logger.error(f"Failed to issue developer API key: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create API key",
        )


@router.get(
    "/keys",
    summary="List registered API key prefixes and usage telemetry",
    status_code=status.HTTP_200_OK,
)
async def list_developer_api_keys():
    """Return masked API key records (never exposes raw secrets or hashes)."""
    try:
        items = await api_key_service.list_keys(limit=50)
        return {"status": "ok", "keys": items}
    except Exception as exc:
        logger.error(f"Failed to list developer API keys: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve API key list",
        )


@router.delete(
    "/keys/{key_id}",
    summary="Revoke an existing API key by ID",
    status_code=status.HTTP_200_OK,
)
async def revoke_developer_api_key(key_id: int, request: Request):
    try:
        caller_ip = _extract_client_ip(request)
        account = await get_optional_account(request)
        exists, owner_ip = await api_key_service.get_key_owner_info(key_id)
        if not exists:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
        is_admin = account is not None and (account.role or "").strip().lower() == "admin"
        same_ip_creator = bool(owner_ip and owner_ip == caller_ip)
        if not (is_admin or same_ip_creator):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Hanya pembuat IP asal atau admin yang dapat mencabut API key ini.",
            )
        revoked = await api_key_service.revoke_key(key_id)
        if not revoked:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
        return {"status": "revoked", "key": revoked}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"Failed to revoke API key {key_id}: {exc}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to revoke API key",
        )


@router.get(
    "/verify",
    summary="Verify Bearer or X-Api-Key token and check rate-limit quota",
    status_code=status.HTTP_200_OK,
)
async def verify_developer_api_key(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-Api-Key"),
):
    token = extract_api_token(authorization=authorization, x_api_key=x_api_key)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Provide Authorization: Bearer <API_KEY> or X-Api-Key header",
        )
    result = await api_key_service.verify_and_track(token)
    if not result.get("valid"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=result.get("detail", "Invalid API key"))
    if not result.get("allowed"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=result.get("detail", "Rate limit exceeded"),
        )
    return result


def render_swagger_docs_with_keygen() -> HTMLResponse:
    """Serve Swagger UI augmented with an inline self-service Create API Key toolbar."""
    base_resp = get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="Market Intel Terminal API - Swagger UI & API Keys",
        swagger_ui_parameters={"persistAuthorization": True},
    )
    toolbar_html = """
<div id="idx-keygen-bar" style="background:#0A0E17;border-bottom:1px solid rgba(255,255,255,0.1);padding:14px 20px;font-family:Inter,system-ui,sans-serif;color:#E2E8F0;">
  <div style="max-width:1420px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;">
    <div>
      <div style="font-size:14px;font-weight:700;color:#FFFFFF;">Market Intel Terminal API</div>
      <div style="font-size:12px;color:#94A3B8;">Create a free public API key (60 req/min) to authenticate requests via Bearer or X-Api-Key.</div>
    </div>
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
      <input id="idxKeyLabel" type="text" maxlength="80" placeholder="Key label (e.g. Portfolio Bot)" style="background:#060911;border:1px solid rgba(255,255,255,0.15);border-radius:6px;padding:8px 10px;color:#FFFFFF;font-size:12px;min-width:210px;" />
      <button id="idxCreateKeyBtn" type="button" style="background:#E1242E;color:#FFFFFF;border:none;border-radius:6px;padding:8px 14px;font-size:12px;font-weight:700;cursor:pointer;">Create API Key</button>
      <a href="/api-docs" style="color:#38BDF8;font-size:12px;text-decoration:none;padding:6px 10px;border:1px solid rgba(56,189,248,0.3);border-radius:6px;">Full Docs Portal</a>
    </div>
  </div>
  <div id="idxKeyResult" style="display:none;max-width:1420px;margin:10px auto 0;background:#060911;border:1px solid rgba(16,185,129,0.35);border-radius:6px;padding:10px 12px;font-size:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;">
    <div>
      <span style="color:#34D399;font-weight:700;">API Key Created (copy now, shown once): </span>
      <code id="idxKeyValue" style="color:#FFFFFF;font-family:monospace;user-select:all;"></code>
    </div>
    <div style="display:flex;gap:8px;">
      <button id="idxCopyKeyBtn" type="button" style="background:#1E293B;color:#FFFFFF;border:1px solid rgba(255,255,255,0.15);border-radius:5px;padding:5px 10px;font-size:11px;cursor:pointer;">Copy Key</button>
      <button id="idxApplyAuthBtn" type="button" style="background:#059669;color:#FFFFFF;border:none;border-radius:5px;padding:5px 10px;font-size:11px;font-weight:700;cursor:pointer;">Authorize Swagger</button>
    </div>
  </div>
  <div id="idxKeyError" style="display:none;max-width:1420px;margin:8px auto 0;color:#FB7185;font-size:12px;"></div>
</div>
<script>
(function() {
  var btn = document.getElementById('idxCreateKeyBtn');
  var input = document.getElementById('idxKeyLabel');
  var box = document.getElementById('idxKeyResult');
  var valEl = document.getElementById('idxKeyValue');
  var errEl = document.getElementById('idxKeyError');
  var copyBtn = document.getElementById('idxCopyKeyBtn');
  var authBtn = document.getElementById('idxApplyAuthBtn');
  var latestKey = '';

  if (btn) {
    btn.addEventListener('click', async function() {
      errEl.style.display = 'none';
      btn.disabled = true;
      btn.textContent = 'Creating...';
      try {
        var label = (input && input.value ? input.value.trim() : '') || 'Swagger API Client';
        var res = await fetch('/api/v1/developer/keys', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: label })
        });
        var data = await res.json();
        if (!res.ok || !data.key || !data.key.api_key) {
          throw new Error(data.detail || 'Failed to create key');
        }
        latestKey = data.key.api_key;
        valEl.textContent = latestKey;
        box.style.display = 'flex';
      } catch (e) {
        errEl.textContent = e && e.message ? e.message : 'Unable to create API key';
        errEl.style.display = 'block';
      } finally {
        btn.disabled = false;
        btn.textContent = 'Create API Key';
      }
    });
  }
  if (copyBtn) {
    copyBtn.addEventListener('click', function() {
      if (!latestKey || !navigator.clipboard) return;
      navigator.clipboard.writeText(latestKey);
      copyBtn.textContent = 'Copied';
      setTimeout(function() { copyBtn.textContent = 'Copy Key'; }, 1500);
    });
  }
  if (authBtn) {
    authBtn.addEventListener('click', function() {
      if (!latestKey) return;
      if (window.ui && typeof window.ui.preauthorizeApiKey === 'function') {
        window.ui.preauthorizeApiKey('BearerAuth', latestKey);
        authBtn.textContent = 'Authorized';
        setTimeout(function() { authBtn.textContent = 'Authorize Swagger'; }, 1800);
      }
    });
  }
})();
</script>
<div id="swagger-ui">"""
    html = base_resp.body.decode("utf-8").replace('<div id="swagger-ui">', toolbar_html, 1)
    return HTMLResponse(content=html, status_code=200)
