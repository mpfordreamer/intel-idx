"""Async-safe email delivery supporting HTTPS 443 relays (Apps Script / Brevo) and SMTP 587/465 failover."""

import asyncio
from email.message import EmailMessage
import html
import smtplib
import ssl
from typing import Awaitable, Callable

from app.config import get_settings
from app.utils.http_client import get_http_client
from app.utils.logger import get_logger

logger = get_logger("services.email")


class EmailBlockedError(RuntimeError):
    """Raised when outbound SMTP ports 587 and 465 are blocked or time out."""


def has_https_email_relay() -> bool:
    """Return True when an HTTPS port 443 email relay (Apps Script or Brevo) is configured."""
    settings = get_settings()
    return bool(
        (settings.GMAIL_WEBHOOK_URL or "").strip()
        or (settings.BREVO_API_KEY or "").strip()
    )


def is_smtp_configured() -> bool:
    """Return True when HTTPS email relay OR SMTP host, username, and password are configured."""
    if has_https_email_relay():
        return True
    settings = get_settings()
    return bool(
        (settings.SMTP_HOST or "").strip()
        and (settings.SMTP_USER or "").strip()
        and (settings.SMTP_PASSWORD or "").strip()
    )


def _normalize_locale(locale: str | None) -> str:
    return "en" if (locale or "").strip().lower().startswith("en") else "id"


def _brand_name() -> str:
    return (get_settings().APP_NAME or "AlterAI Market ID").strip()


def _sender_display_name() -> str:
    settings = get_settings()
    return (settings.SMTP_FROM_NAME or settings.APP_NAME or "AlterAI Market ID").strip()


def _render_html_template(
    *,
    lang: str = "id",
    title: str,
    greeting: str,
    intro: str,
    cta_label: str,
    action_url: str,
    expiry_note: str,
    ignore_note: str,
    fallback_label: str,
) -> str:
    safe_lang = "en" if lang == "en" else "id"
    safe_brand = html.escape(_brand_name())
    safe_title = html.escape(title)
    safe_greeting = html.escape(greeting)
    safe_intro = html.escape(intro)
    safe_cta = html.escape(cta_label)
    safe_url = html.escape(action_url, quote=True)
    safe_expiry = html.escape(expiry_note)
    safe_ignore = html.escape(ignore_note)
    safe_fallback = html.escape(fallback_label)

    return f"""<!DOCTYPE html>
<html lang="{safe_lang}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
</head>
<body bgcolor="#FFFFFF" style="margin:0;padding:16px 12px;background-color:#FFFFFF;color:#334155;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" bgcolor="#FFFFFF" style="background-color:#FFFFFF;">
    <tr>
      <td align="center" bgcolor="#FFFFFF" style="padding:8px 0;background-color:#FFFFFF;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" bgcolor="#FFFFFF" style="max-width:520px;margin:0 auto;background-color:#FFFFFF;border:1px solid #E5E7EB;border-radius:10px;text-align:left;">
          <tr>
            <td style="padding:26px 28px 18px 28px;border-bottom:1px solid #E5E7EB;">
              <h1 style="margin:0;font-size:18px;font-weight:700;color:#0F172A;letter-spacing:-0.01em;">{safe_brand}</h1>
              <div style="font-size:13px;color:#475569;margin-top:4px;">{safe_title}</div>
            </td>
          </tr>
          <tr>
            <td style="padding:24px 28px;font-size:14px;line-height:1.6;color:#334155;">
              <p style="margin:0 0 12px 0;color:#0F172A;font-weight:600;">{safe_greeting}</p>
              <p style="margin:0 0 20px 0;">{safe_intro}</p>
              <table role="presentation" cellspacing="0" cellpadding="0" style="margin:0 0 20px 0;">
                <tr>
                  <td style="border-radius:8px;background-color:#C81E27;">
                    <a href="{safe_url}" target="_blank" rel="noopener noreferrer" style="display:inline-block;padding:13px 24px;font-size:14px;font-weight:600;color:#FFFFFF;text-decoration:none;cursor:pointer;">
                      {safe_cta}
                    </a>
                  </td>
                </tr>
              </table>
              <p style="margin:0 0 12px 0;font-size:12px;color:#475569;">{safe_expiry}</p>
              <p style="margin:0 0 6px 0;font-size:12px;color:#475569;">{safe_fallback}</p>
              <p style="margin:0 0 18px 0;font-size:12px;word-break:break-all;">
                <a href="{safe_url}" style="color:#B91C1C;text-decoration:underline;cursor:pointer;">{safe_url}</a>
              </p>
              <p style="margin:0;padding-top:14px;border-top:1px solid #E5E7EB;font-size:12px;color:#475569;">
                {safe_ignore}
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _build_activation_message(full_name: str, activation_url: str, ttl_hours: int, locale: str) -> tuple[str, str, str]:
    lang = _normalize_locale(locale)
    name = (full_name or "Investor").strip()
    brand = _brand_name()
    if lang == "en":
        subject = f"Activate your {brand} account"
        greeting = f"Hello {name},"
        intro = f"Thank you for registering with {brand}. Click the button below to verify your Gmail address and activate your account."
        cta = "Activate Account"
        expiry = f"This activation link expires in {ttl_hours} hours."
        fallback = "If the button above does not open, copy and paste this URL into your browser:"
        ignore = "If you did not create this account, you can safely ignore this email."
    else:
        subject = f"Aktivasi Akun {brand} Anda"
        greeting = f"Halo {name},"
        intro = f"Terima kasih telah mendaftar di {brand}. Klik tombol di bawah ini untuk memverifikasi alamat Gmail dan mengaktifkan akun Anda."
        cta = "Aktivasi Akun"
        expiry = f"Tautan aktivasi ini berlaku selama {ttl_hours} jam."
        fallback = "Jika tombol di atas tidak terbuka, salin dan tempel tautan berikut ke browser Anda:"
        ignore = "Jika Anda tidak merasa mendaftar, Anda dapat mengabaikan email ini."

    plain = f"{greeting}\n\n{intro}\n\n{cta}: {activation_url}\n\n{expiry}\n{ignore}\n"
    html_body = _render_html_template(
        lang=lang,
        title=subject,
        greeting=greeting,
        intro=intro,
        cta_label=cta,
        action_url=activation_url,
        expiry_note=expiry,
        ignore_note=ignore,
        fallback_label=fallback,
    )
    return subject, plain, html_body


def _build_password_reset_message(full_name: str, reset_url: str, ttl_minutes: int, locale: str) -> tuple[str, str, str]:
    lang = _normalize_locale(locale)
    name = (full_name or "Investor").strip()
    brand = _brand_name()
    if lang == "en":
        subject = f"Reset your {brand} password"
        greeting = f"Hello {name},"
        intro = f"We received a request to reset the password for your {brand} account. Click the button below to set a new password."
        cta = "Reset Password"
        expiry = f"This password reset link expires in {ttl_minutes} minutes and can only be used once."
        fallback = "If the button above does not open, copy and paste this URL into your browser:"
        ignore = "If you did not request a password reset, you can safely ignore this email. Your password will remain unchanged."
    else:
        subject = f"Atur Ulang Kata Sandi {brand}"
        greeting = f"Halo {name},"
        intro = f"Kami menerima permintaan untuk mengatur ulang kata sandi akun {brand} Anda. Klik tombol di bawah ini untuk membuat kata sandi baru."
        cta = "Atur Ulang Kata Sandi"
        expiry = f"Tautan reset kata sandi ini berlaku selama {ttl_minutes} menit dan hanya dapat digunakan satu kali."
        fallback = "Jika tombol di atas tidak terbuka, salin dan tempel tautan berikut ke browser Anda:"
        ignore = "Jika Anda tidak meminta reset kata sandi, abaikan email ini. Kata sandi akun Anda tetap aman."

    plain = f"{greeting}\n\n{intro}\n\n{cta}: {reset_url}\n\n{expiry}\n{ignore}\n"
    html_body = _render_html_template(
        lang=lang,
        title=subject,
        greeting=greeting,
        intro=intro,
        cta_label=cta,
        action_url=reset_url,
        expiry_note=expiry,
        ignore_note=ignore,
        fallback_label=fallback,
    )
    return subject, plain, html_body


async def _send_via_apps_script(recipient: str, subject: str, plain_body: str, html_body: str) -> None:
    settings = get_settings()
    webhook_url = (settings.GMAIL_WEBHOOK_URL or "").strip()
    webhook_secret = (settings.GMAIL_WEBHOOK_SECRET or "").strip()
    from_name = _sender_display_name()

    client = get_http_client()
    resp = await client.post(
        webhook_url,
        json={
            "secret": webhook_secret,
            "to": recipient.strip(),
            "subject": subject,
            "text": plain_body,
            "html": html_body,
            "from_name": from_name,
        },
        timeout=12.0,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Gmail webhook HTTP {resp.status_code}")
    try:
        parsed = resp.json()
    except ValueError as exc:
        # Non-JSON HTML usually indicates the Web App access level is not set to Anyone.
        raise RuntimeError("Gmail webhook returned non-JSON response; verify Web App access is set to Anyone.") from exc
    if not isinstance(parsed, dict) or parsed.get("ok") is not True:
        err_msg = parsed.get("error") if isinstance(parsed, dict) else "rejected"
        raise RuntimeError(f"Gmail webhook error: {err_msg}")


async def _send_via_brevo(recipient: str, subject: str, plain_body: str, html_body: str) -> None:
    settings = get_settings()
    api_key = (settings.BREVO_API_KEY or "").strip()
    sender_email = (settings.SMTP_FROM_EMAIL or settings.SMTP_USER or "").strip()
    sender_name = _sender_display_name()
    if not sender_email:
        raise RuntimeError("SMTP_FROM_EMAIL or SMTP_USER is required for Brevo sender.")

    client = get_http_client()
    resp = await client.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": api_key, "Accept": "application/json"},
        json={
            "sender": {"name": sender_name, "email": sender_email},
            "to": [{"email": recipient.strip()}],
            "subject": subject,
            "textContent": plain_body,
            "htmlContent": html_body,
        },
        timeout=12.0,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Brevo API HTTP {resp.status_code}: {resp.text[:200]}")


def _send_smtp_once(
    *,
    host: str,
    port: int,
    use_tls: bool,
    user: str,
    password: str,
    msg: EmailMessage,
    timeout: float = 6.0,
) -> None:
    ssl_context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ssl_context, timeout=timeout) as server:
            server.login(user, password)
            server.send_message(msg)
        return
    with smtplib.SMTP(host, port, timeout=timeout) as server:
        server.ehlo()
        if use_tls:
            server.starttls(context=ssl_context)
            server.ehlo()
        server.login(user, password)
        server.send_message(msg)


def _send_smtp_sync(recipient: str, subject: str, plain_body: str, html_body: str) -> None:
    settings = get_settings()
    host = (settings.SMTP_HOST or "").strip()
    primary_port = int(settings.SMTP_PORT or 587)
    user = (settings.SMTP_USER or "").strip()
    password = (settings.SMTP_PASSWORD or "").strip()
    from_email = (settings.SMTP_FROM_EMAIL or user).strip()
    from_name = _sender_display_name()

    if not (host and user and password):
        raise RuntimeError("SMTP credentials are not configured.")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{from_email}>"
    msg["To"] = recipient.strip()
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    fallback_port = 465 if primary_port != 465 else 587
    last_exc: Exception | None = None
    for port in (primary_port, fallback_port):
        try:
            _send_smtp_once(
                host=host,
                port=port,
                use_tls=(port != 465 and settings.SMTP_USE_TLS),
                user=user,
                password=password,
                msg=msg,
                timeout=6.0,
            )
            return
        except smtplib.SMTPAuthenticationError:
            raise
        except (TimeoutError, OSError, smtplib.SMTPException) as exc:
            last_exc = exc
            logger.warning(f"SMTP port {port} failed for {host}: {exc}")

    if isinstance(last_exc, (TimeoutError, OSError)):
        raise EmailBlockedError(
            f"Outbound SMTP ports {primary_port}/{fallback_port} unreachable: {last_exc}"
        ) from last_exc
    raise RuntimeError(f"SMTP delivery failed: {last_exc}")


async def _deliver_email(recipient: str, subject: str, plain_body: str, html_body: str) -> str:
    settings = get_settings()
    attempts: list[tuple[str, Callable[[], Awaitable[None]]]] = []
    if (settings.GMAIL_WEBHOOK_URL or "").strip():
        attempts.append(("apps_script_https", lambda: _send_via_apps_script(recipient, subject, plain_body, html_body)))
    if (settings.BREVO_API_KEY or "").strip():
        attempts.append(("brevo_https", lambda: _send_via_brevo(recipient, subject, plain_body, html_body)))
    if (settings.SMTP_HOST or "").strip() and (settings.SMTP_USER or "").strip() and (settings.SMTP_PASSWORD or "").strip():
        attempts.append(("smtp", lambda: asyncio.to_thread(_send_smtp_sync, recipient, subject, plain_body, html_body)))

    if not attempts:
        raise RuntimeError("No email delivery transport is configured.")

    last_exc: Exception | None = None
    for name, fn in attempts:
        try:
            await fn()
            return name
        except Exception as exc:
            last_exc = exc
            logger.warning(f"Email delivery via {name} failed for {recipient}: {exc}")

    assert last_exc is not None
    raise last_exc


async def send_activation_email(
    *,
    recipient: str,
    full_name: str,
    activation_url: str,
    ttl_seconds: int,
    locale: str = "id",
) -> None:
    ttl_hours = max(1, ttl_seconds // 3600)
    subject, plain_body, html_body = _build_activation_message(
        full_name=full_name,
        activation_url=activation_url,
        ttl_hours=ttl_hours,
        locale=locale,
    )
    via = await _deliver_email(recipient, subject, plain_body, html_body)
    logger.info(f"Sent activation email to {recipient} via {via} (locale={_normalize_locale(locale)})")


async def send_password_reset_email(
    *,
    recipient: str,
    full_name: str,
    reset_url: str,
    ttl_seconds: int,
    locale: str = "id",
) -> None:
    ttl_minutes = max(1, ttl_seconds // 60)
    subject, plain_body, html_body = _build_password_reset_message(
        full_name=full_name,
        reset_url=reset_url,
        ttl_minutes=ttl_minutes,
        locale=locale,
    )
    via = await _deliver_email(recipient, subject, plain_body, html_body)
    logger.info(f"Sent password reset email to {recipient} via {via} (locale={_normalize_locale(locale)})")
