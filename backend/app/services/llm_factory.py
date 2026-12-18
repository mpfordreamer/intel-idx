"""
llm_factory.py — Enterprise Multi-Tier Resilient LLM Provider Factory.
Provides seamless automatic failover across 3 tiers:
  Tier 1: Google AI Studio (Gemini)
  Tier 2: Groq Cloud (openai/gpt-oss-120b)
  Tier 3: Local Docker Qwen (qwen2.5:7b on-premise)

Invariants:
- Token limit and quota exhaustion errors are printed strictly to terminal stdout.
  They are NEVER returned or dispatched to users or social media channels.
- Provides individual health checks for each of the 3 model tiers.
"""

import asyncio
import json
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.utils.activity_logger import log_activity, record_ai_model_usage
from app.utils.errors import is_token_or_quota_error
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("services.llm_factory")
settings = get_settings()

_REASONING_MODEL_HINTS = ("gemini-3.5", "deepseek", "o1", "o3", "gpt-oss")
_MIN_REASONING_MAX_TOKENS = 1000
_BIFROST_STREAM_OPTIONS = {"include_usage": True}


def is_bifrost_endpoint(base_url: Optional[str], tier_name: Optional[str] = None) -> bool:
    """Return True only when the target URL or tier routes to Bifrost Gateway."""
    if tier_name and "bifrost" in tier_name.lower():
        return True
    clean_url = (base_url or "").strip().rstrip("/")
    if not clean_url:
        return False
    bifrost_url = (getattr(get_settings(), "BIFROST_BASE_URL", None) or "").strip().rstrip("/")
    return bool(bifrost_url and clean_url == bifrost_url)


def _is_disallowed_model(model_name: Optional[str], purpose: str = "default") -> bool:
    low = str(model_name or "").strip().lower()
    if not low:
        return True
    if "deepseek" in low and (purpose == "broadcast" or not getattr(get_settings(), "ALLOW_DEEPSEEK_MODELS", False)):
        return True
    return False


def build_bifrost_streaming_kwargs(
    base_url: Optional[str],
    tier_name: Optional[str] = None,
    extra_model_kwargs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Enable streaming with stream_options.include_usage specifically for Bifrost callers."""
    merged_model_kwargs = dict(extra_model_kwargs) if extra_model_kwargs else {}
    if not is_bifrost_endpoint(base_url, tier_name=tier_name):
        return {"model_kwargs": merged_model_kwargs} if merged_model_kwargs else {}

    merged_model_kwargs["stream_options"] = dict(_BIFROST_STREAM_OPTIONS)
    return {
        "streaming": True,
        "stream_usage": True,
        "model_kwargs": merged_model_kwargs,
    }


def effective_reasoning_max_tokens(max_tokens: Optional[int], model_name: Optional[str]) -> int:
    """Ensure reasoning models retain token budget after internal thinking tokens."""
    requested = int(max_tokens or 3000)
    low_model = str(model_name or "").lower()
    if requested < _MIN_REASONING_MAX_TOKENS and any(h in low_model for h in _REASONING_MODEL_HINTS):
        return _MIN_REASONING_MAX_TOKENS
    return requested


class LLMFactory:
    """Centralized Factory managing resilient LLM execution with multi-tier failover."""

    _model_cache: Dict[Tuple[int, str, str, float, int], ChatOpenAI] = {}

    @classmethod
    def _build_9router_tier(cls) -> Optional[Dict[str, Any]]:
        cfg = get_settings()
        nine_url = (
            getattr(cfg, "NINE_ROUTER_EFFECTIVE_URL", None)
            or getattr(cfg, "NINE_ROUTER_BASE_URL", None)
            or ""
        ).strip().rstrip("/")
        nine_key = (
            getattr(cfg, "NINE_ROUTER_EFFECTIVE_KEY", None)
            or getattr(cfg, "NINE_ROUTER_API_KEY", None)
            or ""
        ).strip()
        nine_model = (
            getattr(cfg, "NINE_ROUTER_EFFECTIVE_MODEL", None)
            or getattr(cfg, "NINE_ROUTER_MODEL", None)
            or "free-model-combo"
        ).strip()
        if not (nine_url and nine_key):
            return None
        return {
            "tier": 0,
            "name": "9Router Gateway (Free Model Combo)",
            "model": nine_model,
            "base_url": nine_url,
            "api_key": nine_key,
            "timeout": 45.0,
            "max_tokens": 1800,
        }

    @classmethod
    def _build_bifrost_tier(cls) -> Optional[Dict[str, Any]]:
        cfg = get_settings()
        bifrost_url = (getattr(cfg, "BIFROST_BASE_URL", None) or "").strip().rstrip("/")
        bifrost_key = (getattr(cfg, "BIFROST_API_KEY", None) or "").strip()
        if not (bifrost_url and bifrost_key):
            return None
        return {
            "tier": 0,
            "name": "Bifrost Gateway",
            "model": (getattr(cfg, "LLM_MODEL_NAME", None) or "default").strip(),
            "base_url": bifrost_url,
            "api_key": bifrost_key,
            "timeout": 60.0,
            "max_tokens": 3000,
        }

    @classmethod
    def get_tier_configs(cls, purpose: str = "default") -> List[Dict[str, Any]]:
        """Return ordered provider tiers according to domain/purpose routing policy."""
        cfg = get_settings()
        norm_purpose = (purpose or "default").strip().lower()
        candidates: List[Dict[str, Any]] = []

        bifrost_tier = cls._build_bifrost_tier()
        nine_tier = cls._build_9router_tier()
        ai_mode = str(getattr(cfg, "AI_ROUTER_MODE", "default") or "default").strip().lower()

        # Only IHSG macro & Gold XAU put Bifrost first; Broadcast, Landing, Stocks, Terminal & Global prefer 9Router.
        if norm_purpose in ("xau", "gold", "ihsg", "idx", "bifrost_first"):
            if bifrost_tier:
                candidates.append(bifrost_tier)
            if nine_tier:
                candidates.append(nine_tier)
        elif norm_purpose in ("broadcast", "landing", "stocks", "global", "terminal", "9router"):
            if nine_tier:
                candidates.append(nine_tier)
        else:
            if ai_mode == "bifrost":
                if bifrost_tier:
                    candidates.append(bifrost_tier)
                if nine_tier:
                    candidates.append(nine_tier)
            else:
                if nine_tier:
                    candidates.append(nine_tier)
                if bifrost_tier:
                    candidates.append(bifrost_tier)

        gemini_key = getattr(settings, "GEMINI_API_KEY", None)
        if gemini_key:
            candidates.append(
                {
                    "tier": 0,
                    "name": "Google AI Studio (Gemini)",
                    "model": getattr(settings, "GEMINI_MODEL", None) or "gemini-3.8-flash",
                    "base_url": getattr(settings, "GEMINI_BASE_URL", None) or "https://generativelanguage.googleapis.com/v1beta/openai/",
                    "api_key": gemini_key,
                    "timeout": 60.0,
                    "max_tokens": 3000,
                }
            )

        groq_key = getattr(settings, "GROQ_API_KEY", None)
        if groq_key:
            candidates.append(
                {
                    "tier": 0,
                    "name": "Groq Cloud (Fast Failover)",
                    "model": getattr(settings, "GROQ_MODEL", None) or "openai/gpt-oss-120b",
                    "base_url": getattr(settings, "GROQ_BASE_URL", None) or "https://api.groq.com/openai/v1",
                    "api_key": groq_key,
                    "timeout": 60.0,
                    "max_tokens": 3000,
                }
            )

        local_qwen_url = getattr(settings, "LOCAL_QWEN_URL", None)
        if local_qwen_url:
            candidates.append(
                {
                    "tier": 0,
                    "name": "Local Docker Qwen (On-Premise)",
                    "model": getattr(settings, "LOCAL_QWEN_MODEL", None) or "qwen2.5:7b",
                    "base_url": local_qwen_url,
                    "api_key": getattr(settings, "LOCAL_QWEN_API_KEY", None) or "ollama",
                    "timeout": 60.0,
                    "max_tokens": 2048,
                }
            )

        tiers: List[Dict[str, Any]] = []
        for idx, cfg in enumerate(
            [c for c in candidates if not _is_disallowed_model(c.get("model"), purpose=norm_purpose)],
            start=1,
        ):
            numbered = dict(cfg)
            numbered["tier"] = idx
            tiers.append(numbered)
        return tiers

    @classmethod
    def create_chat_model_for_purpose(
        cls,
        purpose: str = "broadcast",
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
    ) -> Optional[ChatOpenAI]:
        """Return ChatOpenAI for the first available healthy tier matching the given purpose."""
        tiers = cls.get_tier_configs(purpose=purpose)
        for cfg in tiers:
            if LLMCircuitBreaker.is_tier_available(cfg["name"]):
                return cls.create_chat_model_for_tier(cfg, temperature=temperature, max_tokens=max_tokens)
        return cls.create_chat_model_for_tier(tiers[0], temperature=temperature, max_tokens=max_tokens) if tiers else None

    @classmethod
    def is_purpose_available(cls, purpose: str = "broadcast") -> bool:
        tiers = cls.get_tier_configs(purpose=purpose)
        return bool(tiers and LLMCircuitBreaker.is_any_tier_available([t["name"] for t in tiers]))

    @classmethod
    def create_chat_model_for_tier(
        cls,
        tier_cfg: Dict[str, Any],
        temperature: float = 0.0,
        max_tokens: Optional[int] = None,
    ) -> ChatOpenAI:
        """Return a cached ChatOpenAI client for the given tier and sampling parameters."""
        effective_max_tokens = effective_reasoning_max_tokens(
            max_tokens or tier_cfg.get("max_tokens", 3000),
            str(tier_cfg.get("model", "")),
        )
        cache_key = (
            int(tier_cfg.get("tier", 0)),
            str(tier_cfg["model"]),
            str(tier_cfg["base_url"]),
            float(temperature),
            int(effective_max_tokens),
        )
        cached = cls._model_cache.get(cache_key)
        if cached is not None:
            return cached

        base_model_kwargs: Dict[str, Any] = {}
        if "gpt-oss" in str(tier_cfg["model"]).lower():
            base_model_kwargs["reasoning_effort"] = "low"

        extra_kwargs = build_bifrost_streaming_kwargs(
            tier_cfg.get("base_url"),
            tier_name=tier_cfg.get("name"),
            extra_model_kwargs=base_model_kwargs or None,
        )

        instance = ChatOpenAI(
            model=tier_cfg["model"],
            openai_api_key=tier_cfg["api_key"] or "none",
            openai_api_base=tier_cfg["base_url"],
            temperature=temperature,
            max_tokens=effective_max_tokens,
            timeout=tier_cfg.get("timeout", 20.0),
            max_retries=1,
            **extra_kwargs,
        )
        cls._model_cache[cache_key] = instance
        return instance

    @classmethod
    async def test_tier_health(cls, tier_number: int) -> Dict[str, Any]:
        """
        Probes the health of a specific tier by performing a lightweight 5-token ping.
        Returns health status, latency in ms, and diagnostics.
        """
        tiers = {cfg["tier"]: cfg for cfg in cls.get_tier_configs()}
        cfg = tiers.get(tier_number)
        if not cfg:
            return {"tier": tier_number, "status": "UNKNOWN_TIER", "error": f"Tier {tier_number} not defined"}

        if not cfg["api_key"] and tier_number < 3:
            return {
                "tier": tier_number,
                "name": cfg["name"],
                "model": cfg["model"],
                "status": "UNCONFIGURED",
                "error": "API Key is missing",
            }

        start = time.perf_counter()
        try:
            llm = cls.create_chat_model_for_tier(cfg)
            res = await llm.ainvoke([HumanMessage(content="Hello! Respond with exactly: OK")])
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            content = (res.content if isinstance(res.content, str) else str(res.content)).strip()
            return {
                "tier": tier_number,
                "name": cfg["name"],
                "model": cfg["model"],
                "status": "HEALTHY",
                "latency_ms": duration_ms,
                "sample_response": content[:30],
            }
        except Exception as e:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            return {
                "tier": tier_number,
                "name": cfg["name"],
                "model": cfg["model"],
                "status": "UNHEALTHY",
                "latency_ms": duration_ms,
                "error": str(e),
            }

    @classmethod
    async def test_all_tiers_health(cls) -> Dict[str, Any]:
        """Runs health checks across all 3 tiers concurrently."""
        configs = cls.get_tier_configs()
        results = list(await asyncio.gather(*(cls.test_tier_health(cfg["tier"]) for cfg in configs)))
        return {
            "tiers": results,
            "all_healthy": all(r["status"] == "HEALTHY" for r in results),
        }

    @classmethod
    async def invoke_resilient(
        cls,
        messages: List[BaseMessage],
        temperature: float = 0.0,
        max_tokens: int = 3000,
        purpose: str = "default",
    ) -> str:
        """
        Executes prompt through purpose-aware multi-tier fallback chain.
        Zero Outbound Leakage: quota errors log to stdout/terminal only.
        """
        tiers = cls.get_tier_configs(purpose=purpose)
        last_error = None

        for cfg in tiers:
            tier_num = cfg["tier"]
            tier_name = cfg["name"]
            breaker_key = tier_name

            if not cfg["api_key"] and "local" not in tier_name.lower():
                continue

            if not LLMCircuitBreaker.is_tier_available(breaker_key):
                logger.info(
                    f"Tier {tier_num} ({tier_name}) Circuit Breaker is OPEN. Fast-failing to next tier immediately."
                )
                continue

            try:
                log_activity(
                    label="[CONNECT_AI]",
                    summary=f"Dispatching inference to Tier {tier_num}: {tier_name}",
                    details={"model": cfg["model"], "tier": tier_num, "purpose": purpose},
                )

                llm = cls.create_chat_model_for_tier(cfg, temperature=temperature, max_tokens=max_tokens)
                start_time = time.perf_counter()
                response = await llm.ainvoke(messages)
                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

                raw_text = response.content if isinstance(response.content, str) else str(response.content)
                clean_text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()

                if not clean_text:
                    raise ValueError(f"Empty response content returned by Tier {tier_num} ({tier_name})")

                if len(clean_text) < 400 and is_token_or_quota_error(clean_text):
                    raise ValueError(f"Provider returned token error payload: {clean_text[:60]}")

                meta = getattr(response, "response_metadata", None) or {}
                actual_model = str(meta.get("model_name") or meta.get("model") or cfg["model"])
                router_tag = "bifrost" if "bifrost" in tier_name.lower() else ("9router" if "9router" in tier_name.lower() else tier_name.lower())
                record_ai_model_usage(
                    domain=purpose,
                    router=router_tag,
                    configured_model=str(cfg["model"]),
                    actual_model=actual_model,
                    latency_ms=elapsed_ms,
                    success=True,
                )

                log_activity(
                    label="[PROCESS_AI]",
                    summary=f"Inference succeeded on Tier {tier_num} ({tier_name})",
                    details={"tier": tier_num, "model": actual_model, "latency_ms": elapsed_ms, "chars": len(clean_text)},
                )
                LLMCircuitBreaker.record_tier_success(breaker_key)
                return clean_text

            except Exception as e:
                err_str = str(e)
                last_error = err_str
                low_err = err_str.lower()
                router_tag = "bifrost" if "bifrost" in tier_name.lower() else ("9router" if "9router" in tier_name.lower() else tier_name.lower())
                record_ai_model_usage(
                    domain=purpose,
                    router=router_tag,
                    configured_model=str(cfg["model"]),
                    actual_model=str(cfg["model"]),
                    latency_ms=0.0,
                    success=False,
                )

                is_budget_402 = any(w in low_err for w in ("402", "budget_exceeded", "budget exceeded", "payment required"))
                is_quota = is_budget_402 or is_token_or_quota_error(err_str) or any(
                    w in low_err for w in ("429", "rate limit", "quota", "exhausted", "resource_exhausted")
                )

                if is_quota:
                    sys.stdout.write(
                        f"\n\033[93m\033[1m[PROCESS_AI] ⚠️ [TIER {tier_num} LIMIT TOKEN] {tier_name} quota/budget reached: {err_str[:80]}\033[0m\n"
                        f"\033[96m             Auto-switching to Tier {tier_num + 1}...\033[0m\n"
                    )
                    sys.stdout.flush()
                else:
                    logger.warning(
                        f"Tier {tier_num} ({tier_name}) failed: {err_str[:90]}. Trying next fallback tier..."
                    )

                LLMCircuitBreaker.record_tier_failure(
                    breaker_key,
                    is_rate_limit=is_quota,
                    error=err_str,
                    cooldown_seconds=300.0 if is_budget_402 else None,
                )
                continue

        logger.error(f"All LLM tiers exhausted for purpose='{purpose}'. Final error: {last_error}")
        raise RuntimeError(f"All LLM tiers failed to generate response: {last_error}")

    @classmethod
    async def invoke_for_broadcast(
        cls,
        messages: List[BaseMessage],
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str:
        """Execute broadcast synthesis using 9Router free-model-combo (zero DeepSeek/Bifrost)."""
        return await cls.invoke_resilient(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            purpose="broadcast",
        )

    @staticmethod
    def extract_json_dict(raw: str) -> Dict[str, Any]:
        """Parse a JSON object from an LLM reply, stripping markdown code fences safely."""
        if not raw or not isinstance(raw, str):
            return {}
        cleaned = re.sub(r"^\s*```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```\s*$", "", cleaned).strip()
        try:
            data = json.loads(cleaned)
            return data if isinstance(data, dict) else {}
        except Exception:
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if not match:
                return {}
            try:
                data = json.loads(match.group(0))
                return data if isinstance(data, dict) else {}
            except Exception:
                return {}

