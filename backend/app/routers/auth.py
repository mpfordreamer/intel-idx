"""Authentication & Account Portal API router (`/api/v1/auth`)."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.config import get_settings
from app.models.auth_model import AuthAccount
from app.routers.api_keys import _extract_client_ip
from app.schemas.auth_schema import (
    ActionMessageResponse,
    AuthConfigResponse,
    AuthLocale,
    AuthSessionResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    VerifyEmailRequest,
)
from app.services.auth_service import (
    AuthService,
    _is_trusted_proxy_peer,
    extract_bearer_or_cookie_token,
    get_current_account,
    get_optional_account,
    issue_access_token,
    revoke_access_token,
    to_account_out,
)


def _no_store_auth_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication & Account Portal"],
    dependencies=[Depends(_no_store_auth_headers)],
)
auth_service = AuthService()


def _is_https_request(request: Optional[Request]) -> bool:
    if request is None:
        settings = get_settings()
        return settings.ENVIRONMENT.lower() == "production" and not settings.DEBUG
    peer_host = request.client.host if request.client else None
    if _is_trusted_proxy_peer(peer_host):
        xf_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
        if xf_proto in ("https", "http"):
            return xf_proto == "https"
        cf_visitor = request.headers.get("cf-visitor") or ""
        if '"https"' in cf_visitor.lower():
            return True
    return getattr(getattr(request, "url", None), "scheme", "http") == "https"


def _set_auth_cookie(
    response: Response,
    token: str,
    max_age: int,
    request: Optional[Request] = None,
) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=_is_https_request(request),
        path="/",
    )


@router.get(
    "/config",
    response_model=AuthConfigResponse,
    summary="Fetch public authentication UI configuration",
)
async def get_auth_config(request: Request):
    return auth_service.get_public_config(request=request)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    summary="Sign in with username or email",
)
async def login_account(payload: LoginRequest, request: Request, response: Response):
    session_res = await auth_service.login(payload, remote_ip=_extract_client_ip(request), request=request)
    _set_auth_cookie(response, session_res.access_token, session_res.expires_in, request)
    return session_res


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new member account (triggers Gmail activation when enabled)",
)
async def register_account(payload: RegisterRequest, request: Request, response: Response):
    res = await auth_service.register(
        payload,
        remote_ip=_extract_client_ip(request),
        origin_hint=request.headers.get("origin") or request.headers.get("referer"),
        request=request,
    )
    if res.access_token:
        _set_auth_cookie(response, res.access_token, res.expires_in, request)
    return res


@router.post(
    "/verify-email",
    response_model=AuthSessionResponse,
    summary="Verify Gmail activation token and issue active session",
)
async def verify_email_account(payload: VerifyEmailRequest, request: Request, response: Response):
    session_res = await auth_service.verify_email(payload, request=request)
    _set_auth_cookie(response, session_res.access_token, session_res.expires_in, request)
    return session_res


@router.post(
    "/resend-verification",
    response_model=ActionMessageResponse,
    summary="Resend Gmail activation link with cooldown protection",
)
async def resend_verification_email(payload: ResendVerificationRequest, request: Request):
    return await auth_service.resend_verification(
        payload,
        remote_ip=_extract_client_ip(request),
        origin_hint=request.headers.get("origin") or request.headers.get("referer"),
        request=request,
    )


@router.post(
    "/forgot-password",
    response_model=ActionMessageResponse,
    summary="Request password reset link sent to Gmail",
)
async def forgot_password(payload: ForgotPasswordRequest, request: Request):
    return await auth_service.forgot_password(
        payload,
        remote_ip=_extract_client_ip(request),
        origin_hint=request.headers.get("origin") or request.headers.get("referer"),
        request=request,
    )


@router.get(
    "/reset-password/validate",
    response_model=ActionMessageResponse,
    summary="Validate password reset token before rendering password form",
)
async def validate_reset_password_token(
    token: str = Query(min_length=16, max_length=256),
    locale: AuthLocale = Query(default="id"),
):
    return await auth_service.validate_reset_token(token, locale=locale)


@router.post(
    "/reset-password",
    response_model=ActionMessageResponse,
    summary="Consume single-use reset token and update account password",
)
async def reset_password(payload: ResetPasswordRequest, request: Request):
    return await auth_service.reset_password(payload, request=request)


@router.post(
    "/logout",
    summary="Clear web session cookie and revoke active JWT",
)
async def logout_account(request: Request, response: Response):
    token = extract_bearer_or_cookie_token(request)
    if token:
        await revoke_access_token(token)
    cookie_name = get_settings().AUTH_COOKIE_NAME
    response.delete_cookie(key=cookie_name, path="/")
    return {"status": "logged_out"}


@router.get(
    "/session",
    summary="Non-failing session check for frontend bootstrap (returns 200 even when unauthenticated)",
)
async def get_optional_session(
    request: Request,
    account: AuthAccount | None = Depends(get_optional_account),
):
    if account is None:
        return {
            "authenticated": False,
            "token_type": "Bearer",
            "access_token": None,
            "expires_in": 0,
            "account": None,
        }
    settings = get_settings()
    existing_token = extract_bearer_or_cookie_token(request)
    if existing_token:
        ttl = int(settings.AUTH_TOKEN_TTL_SECONDS or 604800)
        token = existing_token
    else:
        token, ttl = issue_access_token(account)
    return {
        "authenticated": True,
        "token_type": "Bearer",
        "access_token": token,
        "expires_in": ttl,
        "account": to_account_out(account),
    }


@router.get(
    "/me",
    response_model=AuthSessionResponse,
    summary="Get current authenticated profile, role badge, and active session token",
)
async def get_me(request: Request, account: AuthAccount = Depends(get_current_account)):
    settings = get_settings()
    existing_token = extract_bearer_or_cookie_token(request)
    if existing_token:
        ttl = int(settings.AUTH_TOKEN_TTL_SECONDS or 604800)
        token = existing_token
    else:
        token, ttl = issue_access_token(account)
    return AuthSessionResponse(
        status="ok",
        access_token=token,
        expires_in=ttl,
        account=to_account_out(account),
    )


@router.patch(
    "/me",
    summary="Update full name, email, or phone number on the active account",
)
async def update_my_profile(
    payload: UpdateProfileRequest,
    request: Request,
    account: AuthAccount = Depends(get_current_account),
):
    updated = await auth_service.update_profile(account.id, payload, request=request)
    return {"status": "updated", "account": updated}


@router.put(
    "/me/password",
    response_model=AuthSessionResponse,
    summary="Change account password cleanly and rotate access token",
)
async def update_my_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    account: AuthAccount = Depends(get_current_account),
):
    session_res = await auth_service.change_password(account.id, payload, request=request)
    _set_auth_cookie(response, session_res.access_token, session_res.expires_in, request)
    return session_res
