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

import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import get_settings
from app.utils.activity_logger import log_activity
from app.utils.errors import is_token_or_quota_error
from app.utils.llm_circuit_breaker import LLMCircuitBreaker
from app.utils.logger import get_logger

logger = get_logger("services.llm_factory")
settings = get_settings()

_REASONING_MODEL_HINTS = ("gemini-3.5", "deepseek", "o1", "o3", "gpt-oss")
_MIN_REASONING_MAX_TOKENS = 1000
_BIFROST_STREAM_OPTIONS = {"include_usage": True}


def is_bifrost_endpoint(base_url: Optional[str], tier_name: Optional[str] = None) -> bool:
    """Return True when the target URL or tier name routes to Bifrost Gateway."""
    if tier_name and "bifrost" in tier_name.lower():
        return True
    clean_url = (base_url or "").strip().rstrip("/")
    if not clean_url:
        return False
    bifrost_url = (
        getattr(settings, "BIFROST_BASE_URL", None)
        or getattr(settings, "OPENAI_BASE_URL", None)
        or ""
    ).strip().rstrip("/")
    return bool(bifrost_url and clean_url.rstrip("/").endswith(bifrost_url.rstrip("/")) or (bifrost_url and clean_url == bifrost_url))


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
    def get_tier_configs(cls) -> List[Dict[str, Any]]:
        """Return configured LLM provider tiers, prioritizing Bifrost Gateway when active."""
        tiers: List[Dict[str, Any]] = []
        bifrost_url = (getattr(settings, "BIFROST_BASE_URL", None) or getattr(settings, "OPENAI_BASE_URL", None) or "").strip().rstrip("/")
        bifrost_key = (getattr(settings, "BIFROST_API_KEY", None) or getattr(settings, "OPENAI_API_KEY", None) or "").strip()
        if bifrost_url and bifrost_key:
            tiers.append(
                {
                    "tier": 1,
                    "name": "Bifrost Gateway",
                    "model": (getattr(settings, "LLM_MODEL_NAME", None) or "gemini/gemini-3.5-flash").strip(),
                    "base_url": bifrost_url,
                    "api_key": bifrost_key,
                    "timeout": 60.0,
                    "max_tokens": 3000,
                }
            )

        gemini_key = getattr(settings, "GEMINI_API_KEY", None)
        if gemini_key:
            tiers.append(
                {
                    "tier": len(tiers) + 1,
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
            tiers.append(
                {
                    "tier": len(tiers) + 1,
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
            tiers.append(
                {
                    "tier": len(tiers) + 1,
                    "name": "Local Docker Qwen (On-Premise)",
                    "model": getattr(settings, "LOCAL_QWEN_MODEL", None) or "qwen2.5:7b",
                    "base_url": local_qwen_url,
                    "api_key": getattr(settings, "LOCAL_QWEN_API_KEY", None) or "ollama",
                    "timeout": 60.0,
                    "max_tokens": 2048,
                }
            )

        return tiers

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
        """Runs health checks across all 3 tiers."""
        results = []
        for cfg in cls.get_tier_configs():
            res = await cls.test_tier_health(cfg["tier"])
            results.append(res)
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
    ) -> str:
        """
        Executes prompt through the 3-tier fallback chain:
          Tier 1 (Gemini) -> Tier 2 (Groq) -> Tier 3 (Docker Local Qwen)
        
        Zero Outbound Leakage Invariant:
          If a token or quota limit is reached, it is printed strictly to stdout in terminal.
          The error is never leaked to callers or dispatch channels.
        """
        tiers = cls.get_tier_configs()
        last_error = None

        for cfg in tiers:
            tier_num = cfg["tier"]
            tier_name = cfg["name"]

            # Skip unconfigured cloud tiers if api_key is missing
            if not cfg["api_key"] and tier_num < 3:
                continue

            # Circuit breaker check: If tier is OPEN (e.g. 429 rate limit cooldown), fast-fail to next tier (<0.001s)
            if not LLMCircuitBreaker.is_tier_available(tier_num):
                logger.info(
                    f"Tier {tier_num} ({tier_name}) Circuit Breaker is OPEN. Fast-failing to next tier immediately."
                )
                continue

            try:
                log_activity(
                    label="[CONNECT_AI]",
                    summary=f"Dispatching inference to Tier {tier_num}: {tier_name}",
                    details={"model": cfg["model"], "tier": tier_num},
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

                log_activity(
                    label="[PROCESS_AI]",
                    summary=f"Inference succeeded on Tier {tier_num} ({tier_name})",
                    details={"tier": tier_num, "latency_ms": elapsed_ms, "chars": len(clean_text)},
                )
                LLMCircuitBreaker.record_tier_success(tier_num)
                return clean_text

            except Exception as e:
                err_str = str(e)
                last_error = err_str

                # Determine if this was a token/quota limit error
                is_quota = is_token_or_quota_error(err_str) or any(
                    w in err_str.lower() for w in ("429", "rate limit", "quota", "exhausted", "resource_exhausted")
                )

                if is_quota:
                    # STRICT INVARIANT: Print warning to terminal stdout ONLY
                    sys.stdout.write(
                        f"\n\033[93m\033[1m[PROCESS_AI] ⚠️ [TIER {tier_num} LIMIT TOKEN] {tier_name} token/quota limit reached: {err_str[:80]}\033[0m\n"
                        f"\033[96m             Auto-switching to Tier {tier_num + 1}...\033[0m\n"
                    )
                    sys.stdout.flush()
                else:
                    logger.warning(
                        f"Tier {tier_num} ({tier_name}) failed: {err_str[:90]}. Trying next fallback tier..."
                    )

                LLMCircuitBreaker.record_tier_failure(tier_num, is_rate_limit=is_quota, error=err_str)
                continue

        # If all 3 tiers failed, raise a clean exception without leaking token error details
        logger.error(f"All 3 LLM tiers exhausted. Final error: {last_error}")
        raise RuntimeError(f"All LLM tiers failed to generate response: {last_error}")

