"""Hermes Gateway HTTP orchestration, AI router resolution, failover, and markdown normalization."""

import json
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings
from app.services.llm_factory import LLMFactory, effective_reasoning_max_tokens
from app.utils.errors import is_token_or_quota_error
from app.utils.http_client import get_http_client
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("services.hermes.gateway")

_VALID_ROUTER_MODES = ("default", "bifrost", "hermes", "9router")
_HERMES_FAILURE_COOLDOWN_UNTIL: float = 0.0
_HERMES_COOLDOWN_SECONDS: float = 180.0
_HERMES_SOFT_ERROR_MARKERS = (
    "cannot compress further",
    "http 400",
    "http 402",
    "budget_exceeded",
    "budget exceeded",
    "credits exhausted",
    "payment required",
    "couldn't connect to the ai model service",
    "use /login to sign in",
    "run `hermes doctor`",
    "rate-limited every one of 3 attempts",
    "rate limit exceeded",
    "token limit exceeded",
    "add a backup provider with",
)

_HERMES_ALLOWED_DOMAINS = ("terminal_chat", "hermes_chat", "hermes_deep", "forensics", "council", "audit", "macro_advisor")


def _is_hermes_soft_error(content: Optional[str]) -> bool:
    """Detect Hermes HTTP 200 error banners so the gateway safely fails over to 9Router."""
    if not content:
        return True
    low = content.lower()
    return any(marker in low for marker in _HERMES_SOFT_ERROR_MARKERS)


def _resolve_failover_purpose(domain: str, failed_router: str) -> str:
    """Select an LLMFactory purpose that avoids retrying the just-failed router tier."""
    dom = (domain or "global").strip().lower()
    if dom in _HERMES_ALLOWED_DOMAINS:
        return "terminal"
    if dom in ("xau", "gold", "ihsg", "idx"):
        return "global" if failed_router == "bifrost" else "xau"
    if dom in ("broadcast", "landing"):
        return dom
    if dom in ("stocks", "stock", "idx_stock", "us_stock"):
        return "stocks"
    return "global"


def resolve_ai_router(
    domain: str = "global",
    override_mode: Optional[str] = None,
    settings_obj: Any = None,
) -> Tuple[str, Optional[Dict[str, str]]]:
    """Resolve active AI router mode ('default', 'bifrost', 'hermes', or '9router') and endpoint config."""
    cfg = settings_obj or get_settings()
    dom = (domain or "global").strip().lower()

    selected = None
    if override_mode and str(override_mode).strip():
        cand = str(override_mode).strip().lower()
        if cand in _VALID_ROUTER_MODES:
            selected = cand

    if not selected:
        domain_val = None
        if dom in ("xau", "gold"):
            domain_val = getattr(cfg, "XAU_AI_ROUTER_MODE", None)
        elif dom in ("ihsg", "idx"):
            domain_val = getattr(cfg, "IHSG_AI_ROUTER_MODE", None)
        elif dom in ("stocks", "stock", "idx_stock", "us_stock"):
            domain_val = getattr(cfg, "STOCKS_AI_ROUTER_MODE", None)
        elif dom == "broadcast":
            domain_val = getattr(cfg, "BROADCAST_AI_ROUTER_MODE", None)
        elif dom == "landing":
            domain_val = "9router"
        elif dom in _HERMES_ALLOWED_DOMAINS:
            domain_val = getattr(cfg, "HERMES_DEEP_ROUTER_MODE", None)

        cand = str(domain_val or getattr(cfg, "AI_ROUTER_MODE", "default") or "default").strip().lower()
        selected = cand if cand in _VALID_ROUTER_MODES else "default"

    if selected == "default" and dom not in _HERMES_ALLOWED_DOMAINS:
        if getattr(cfg, "NINE_ROUTER_EFFECTIVE_URL", None):
            selected = "9router"

    if selected == "hermes":
        endpoints, _ = resolve_hermes_endpoints(cfg)
        if endpoints:
            return "hermes", None
        logger.warning("Hermes router requested but HERMES endpoints missing; falling back to 9router.")
        selected = "9router"

    if selected == "bifrost":
        base = (getattr(cfg, "BIFROST_BASE_URL", None) or "").strip().rstrip("/")
        key = (getattr(cfg, "BIFROST_API_KEY", None) or "").strip()
        model = (getattr(cfg, "LLM_MODEL_NAME", None) or "default").strip()
        if base and key:
            return "bifrost", {"base_url": base, "api_key": key, "model": model}
        logger.warning("Bifrost router requested but BIFROST_BASE_URL/BIFROST_API_KEY incomplete; falling back to 9router.")
        selected = "9router"

    if selected == "9router":
        base = (getattr(cfg, "NINE_ROUTER_EFFECTIVE_URL", None) or getattr(cfg, "NINE_ROUTER_BASE_URL", None) or "").strip().rstrip("/")
        key = (getattr(cfg, "NINE_ROUTER_EFFECTIVE_KEY", None) or getattr(cfg, "NINE_ROUTER_API_KEY", None) or "9router").strip()
        model = (getattr(cfg, "NINE_ROUTER_EFFECTIVE_MODEL", None) or getattr(cfg, "NINE_ROUTER_MODEL", None) or "free-model-combo").strip()
        if base:
            return "9router", {"base_url": base, "api_key": key, "model": model}
        logger.warning("9Router requested but base URL missing; falling back to default.")
        return "default", None

    return "default", None


def resolve_hermes_endpoints(settings_obj) -> tuple[List[str], List[str]]:
    """Build prioritized Hermes Gateway URLs from configured remote or local Hermes endpoints."""
    chat_endpoint = getattr(settings_obj, "HERMES_CHAT_ENDPOINT", None)
    base_url = getattr(settings_obj, "HERMES_BASE_URL", None)
    api_url = getattr(settings_obj, "HERMES_API_URL", None)
    gateway_url = getattr(settings_obj, "HERMES_GATEWAY_URL", None)

    raw_endpoints = []
    if chat_endpoint and str(chat_endpoint).strip():
        raw_endpoints.append(str(chat_endpoint).strip())
    if base_url and str(base_url).strip():
        raw_endpoints.append(f"{str(base_url).strip().rstrip('/')}/chat/completions")
    for root_url in (api_url, gateway_url):
        if root_url and str(root_url).strip():
            clean_root = str(root_url).strip().rstrip("/")
            if clean_root.endswith("/v1"):
                raw_endpoints.append(f"{clean_root}/chat/completions")
            else:
                raw_endpoints.append(f"{clean_root}/v1/chat/completions")

    if not raw_endpoints:
        return [], []

    candidates: List[str] = []
    for ep in raw_endpoints:
        if "127.0.0.1" in ep or "localhost" in ep:
            docker_host_ep = ep.replace("127.0.0.1", "host.docker.internal").replace("localhost", "host.docker.internal")
            if docker_host_ep not in candidates:
                candidates.append(docker_host_ep)
        if ep not in candidates:
            candidates.append(ep)

    gateway_urls = [ep.replace("/v1/chat/completions", "").replace("/chat/completions", "") for ep in candidates]
    return candidates, gateway_urls


async def _read_bifrost_sse_stream(resp: httpx.Response) -> Tuple[str, Optional[str], Dict[str, Any]]:
    """Read Bifrost/OpenAI SSE chunks safely, preserving usage from final choices=[] chunks."""
    content_parts: List[str] = []
    finish_reason: Optional[str] = None
    usage: Dict[str, Any] = {}

    async for raw_line in resp.aiter_lines():
        line = (raw_line or "").strip()
        if not line or not line.startswith("data:"):
            continue
        payload_str = line[5:].strip()
        if payload_str == "[DONE]":
            continue
        try:
            chunk = json.loads(payload_str)
        except Exception:
            continue

        if isinstance(chunk.get("usage"), dict):
            usage = chunk["usage"]

        choices = chunk.get("choices") or []
        if choices:
            choice0 = choices[0] if isinstance(choices[0], dict) else {}
            if choice0.get("finish_reason"):
                finish_reason = choice0.get("finish_reason")
            delta = choice0.get("delta") or choice0.get("message") or {}
            piece = delta.get("content")
            if isinstance(piece, str) and piece:
                content_parts.append(piece)

    return "".join(content_parts), finish_reason, usage


def _build_langchain_messages(messages: List[Dict[str, str]]) -> List[Any]:
    return [
        SystemMessage(content=m["content"]) if m.get("role") == "system" else HumanMessage(content=m["content"])
        for m in messages
    ]


def _parse_sse_text(raw_text: str) -> Tuple[str, Optional[str], Dict[str, Any]]:
    """Extract content, finish_reason, and usage from buffered OpenAI/9Router SSE text."""
    content_parts: List[str] = []
    finish_reason: Optional[str] = None
    usage: Dict[str, Any] = {}
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line or not line.startswith("data:"):
            continue
        payload_str = line[5:].strip()
        if payload_str == "[DONE]":
            continue
        try:
            chunk = json.loads(payload_str)
        except Exception:
            continue
        if isinstance(chunk.get("usage"), dict):
            usage = chunk["usage"]
        choices = chunk.get("choices") or []
        if choices and isinstance(choices[0], dict):
            if choices[0].get("finish_reason"):
                finish_reason = choices[0].get("finish_reason")
            delta = choices[0].get("delta") or choices[0].get("message") or {}
            piece = delta.get("content")
            if isinstance(piece, str) and piece:
                content_parts.append(piece)
    return "".join(content_parts), finish_reason, usage


async def invoke_hermes_gateway(
    chat_endpoints: List[str],
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 3000,
    timeout_seconds: float = 90.0,
    router_domain: str = "global",
    router_mode: Optional[str] = None,
    thinking_mode: bool = False,
) -> str:
    """Send chat completion via configured AI router (default, bifrost, hermes, or 9router) with safe failover."""
    gateway_timeout = httpx.Timeout(float(timeout_seconds), connect=5.0)
    client = get_http_client()
    target_max_tokens = max(max_tokens, 4000) if thinking_mode else max_tokens

    active_router, router_cfg = resolve_ai_router(domain=router_domain, override_mode=router_mode)
    if active_router in ("bifrost", "9router") and router_cfg:
        failover_purpose = _resolve_failover_purpose(router_domain, active_router)
        if active_router == "bifrost" and not LLMCircuitBreaker.is_tier_available("Bifrost Gateway"):
            logger.info("Bifrost Gateway in circuit-breaker cooldown; failing over directly to 9Router chain.")
            return await LLMFactory.invoke_resilient(
                _build_langchain_messages(messages),
                temperature=temperature,
                max_tokens=target_max_tokens,
                purpose=failover_purpose,
            )

        router_ep = f"{router_cfg['base_url']}/chat/completions"
        eff_max_tokens = effective_reasoning_max_tokens(target_max_tokens, router_cfg["model"])
        if thinking_mode:
            eff_max_tokens = max(eff_max_tokens, 4000)
        use_bifrost_stream = active_router == "bifrost"
        router_payload: Dict[str, Any] = {
            "model": router_cfg["model"],
            "messages": messages,
            "temperature": temperature,
            "max_tokens": eff_max_tokens,
            "stream": use_bifrost_stream,
        }
        if use_bifrost_stream:
            router_payload["stream_options"] = {"include_usage": True}

        router_headers = {
            "Authorization": f"Bearer {router_cfg['api_key']}",
            "Content-Type": "application/json",
        }
        try:
            t_start = time.perf_counter()
            if use_bifrost_stream:
                async with client.stream(
                    "POST", router_ep, json=router_payload, headers=router_headers, timeout=gateway_timeout
                ) as r_resp:
                    if r_resp.status_code == 200:
                        actual_model_name: Optional[str] = None
                        ctype = (r_resp.headers.get("content-type") or "").lower()
                        if "application/json" in ctype:
                            raw_bytes = await r_resp.aread()
                            r_data = json.loads(raw_bytes.decode("utf-8"))
                            actual_model_name = r_data.get("model")
                            r_choices = r_data.get("choices") or []
                            r_content = (r_choices[0]["message"].get("content") or "") if r_choices else ""
                            finish_reason = r_choices[0].get("finish_reason") if r_choices else None
                            r_usage = r_data.get("usage") or {}
                        else:
                            r_content, finish_reason, r_usage = await _read_bifrost_sse_stream(r_resp)

                        if r_content and "HTTP 400" not in r_content and not _is_hermes_soft_error(r_content):
                            from app.utils.activity_logger import record_ai_model_usage
                            record_ai_model_usage(
                                domain=router_domain,
                                router=active_router,
                                configured_model=str(router_cfg["model"]),
                                actual_model=str(actual_model_name or router_cfg["model"]),
                                latency_ms=(time.perf_counter() - t_start) * 1000,
                                success=True,
                            )
                            return r_content

                        if _is_hermes_soft_error(r_content) and is_token_or_quota_error(r_content or ""):
                            LLMCircuitBreaker.record_tier_failure(
                                "Bifrost Gateway", is_rate_limit=True, cooldown_seconds=300
                            )

                        reasoning_tokens = (
                            (r_usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
                            if isinstance(r_usage, dict)
                            else None
                        )
                        logger.warning(
                            f"AI Router '{active_router}' stream returned HTTP 200 with empty/error content "
                            f"(finish_reason={finish_reason}, reasoning_tokens={reasoning_tokens}, max_tokens={eff_max_tokens}), failing over."
                        )
                    else:
                        err_raw = (await r_resp.aread()).decode("utf-8", errors="ignore")
                        if r_resp.status_code in (402, 429) or is_token_or_quota_error(err_raw):
                            cooldown = 300 if r_resp.status_code == 402 else 60
                            LLMCircuitBreaker.record_tier_failure(
                                "Bifrost Gateway", is_rate_limit=True, cooldown_seconds=cooldown
                            )
                        logger.warning(
                            f"AI Router '{active_router}' returned HTTP {r_resp.status_code}, failing over to {failover_purpose} chain."
                        )
            else:
                r_resp = await client.post(router_ep, json=router_payload, headers=router_headers, timeout=gateway_timeout)
                if r_resp.status_code == 200:
                    actual_model_name = None
                    ctype = (r_resp.headers.get("content-type") or "").lower()
                    raw_text = r_resp.text or ""
                    if "text/event-stream" in ctype or raw_text.lstrip().startswith("data:"):
                        r_content, finish_reason, r_usage = _parse_sse_text(raw_text)
                    else:
                        r_data = r_resp.json()
                        actual_model_name = r_data.get("model")
                        r_choices = r_data.get("choices", [])
                        r_content = (r_choices[0]["message"].get("content") or "") if r_choices else ""
                        finish_reason = r_choices[0].get("finish_reason") if r_choices else None
                        r_usage = r_data.get("usage") or {}

                    if r_content and "HTTP 400" not in r_content and not _is_hermes_soft_error(r_content):
                        from app.utils.activity_logger import record_ai_model_usage
                        record_ai_model_usage(
                            domain=router_domain,
                            router=active_router,
                            configured_model=str(router_cfg["model"]),
                            actual_model=str(actual_model_name or router_cfg["model"]),
                            latency_ms=(time.perf_counter() - t_start) * 1000,
                            success=True,
                        )
                        return r_content

                    reasoning_tokens = (
                        (r_usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
                        if isinstance(r_usage, dict)
                        else None
                    )
                    logger.warning(
                        f"AI Router '{active_router}' returned HTTP 200 with empty/error content "
                        f"(finish_reason={finish_reason}, reasoning_tokens={reasoning_tokens}, max_tokens={eff_max_tokens}), failing over."
                    )
                else:
                    logger.warning(
                        f"AI Router '{active_router}' returned HTTP {r_resp.status_code}, failing over to {failover_purpose} chain."
                    )
        except Exception as r_exc:
            if active_router == "bifrost" and is_token_or_quota_error(str(r_exc)):
                LLMCircuitBreaker.record_tier_failure(
                    "Bifrost Gateway", is_rate_limit=True, cooldown_seconds=300
                )
            logger.warning(f"AI Router '{active_router}' error ({r_exc}), failing over to {failover_purpose} chain.")

        return await LLMFactory.invoke_resilient(
            _build_langchain_messages(messages),
            temperature=temperature,
            max_tokens=target_max_tokens,
            purpose=failover_purpose,
        )

    global _HERMES_FAILURE_COOLDOWN_UNTIL
    now_mono = time.monotonic()
    hermes_failover_purpose = _resolve_failover_purpose(router_domain, "hermes")
    if now_mono < _HERMES_FAILURE_COOLDOWN_UNTIL:
        return await LLMFactory.invoke_resilient(
            _build_langchain_messages(messages),
            temperature=temperature,
            max_tokens=target_max_tokens,
            purpose=hermes_failover_purpose,
        )

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": target_max_tokens,
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    if chat_endpoints:
        last_err = None
        for endpoint in dict.fromkeys(chat_endpoints):
            try:
                resp = await client.post(endpoint, json=payload, headers=headers, timeout=gateway_timeout)
                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0]["message"].get("content")
                        if not _is_hermes_soft_error(content):
                            _HERMES_FAILURE_COOLDOWN_UNTIL = 0.0
                            from app.utils.activity_logger import record_ai_model_usage
                            record_ai_model_usage(
                                domain=router_domain,
                                router="hermes",
                                configured_model=str(model),
                                actual_model=str(data.get("model") or model),
                                success=True,
                            )
                            return content
                        last_err = f"Hermes internal error banner: {str(content)[:80]}"
                        logger.warning(f"Hermes Gateway returned internal agent error ({str(content)[:80]}), falling back to LLMFactory.")
                else:
                    logger.debug(f"Hermes Gateway at {endpoint} returned status {resp.status_code}: {resp.text[:150]}")
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}".rstrip(": ")
                logger.debug(f"Hermes Gateway attempt at {endpoint} failed: {last_err}")

        _HERMES_FAILURE_COOLDOWN_UNTIL = time.monotonic() + _HERMES_COOLDOWN_SECONDS
        logger.warning(f"Hermes Gateway unreachable ({last_err}), cooling down {_HERMES_COOLDOWN_SECONDS:.0f}s and failing over to 9Router chain.")

    return await LLMFactory.invoke_resilient(
        _build_langchain_messages(messages),
        temperature=temperature,
        max_tokens=target_max_tokens,
        purpose=hermes_failover_purpose,
    )


def clean_institutional_markdown(text: str) -> str:
    """Normalize Unicode punctuation, CP1252 artifacts, and raw double asterisks."""
    if not text:
        return ""

    text = text.replace("\u202f", " ").replace("\u00a0", " ").replace("\u200b", "")
    for dash_char in ["\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212"]:
        text = text.replace(dash_char, "-")

    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    text = text.replace("•", "- ")
    text = text.replace("×", "x").replace("✕", "x").replace("\u00d7", "x")
    text = text.replace("Δ", "Delta ").replace("ρ", "rho ")

    broken_replacements = {
        "Ã—": "x",
        "Ã": "",
        "â€\x94": " - ",
        "â€\x93": "-",
        "â€\x91": "-",
        "â\x80\x91": "-",
        "â\x80\x92": "-",
        "â\x80\x93": "-",
        "â\x80\x94": " - ",
        "â\x80\x95": "-",
        "â\x80\x9c": '"',
        "â\x80\x9d": '"',
        "â\x80\x98": "'",
        "â\x80\x99": "'",
        "â\x80\xa2": "- ",
        "â\x80\xaf": " ",
        "ð\x9f\x93\x8a": "[DATA]",
        "ð\x9f\x9b\xa1": "[RISK]",
        "ð\x9f\x92\xb0": "[CASH]",
        "ð\x9f\x8f\x9b": "[CORP]",
    }
    for broken, repl in broken_replacements.items():
        if broken in text:
            text = text.replace(broken, repl)

    return text.replace("**", "").strip()
