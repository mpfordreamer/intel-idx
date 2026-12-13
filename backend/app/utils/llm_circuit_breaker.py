import asyncio
import json
import time
from typing import Optional, Union
from app.utils.logger import get_logger

logger = get_logger("agents.llm_circuit_breaker")

TierKey = Union[int, str]
CB_REDIS_HASH_KEY = "idx:llm:circuit_breakers"
CB_RESET_EPOCH_KEY = "idx:llm:cb_reset_epoch"


class LLMCircuitBreaker:
    """
    Per-tier circuit breaker protecting inference from LLM quota/budget errors and timeouts.
    Mirrors tier transitions to Redis so separate backend/worker containers stay aligned.
    """

    _tier_data: dict[TierKey, dict] = {}
    _default_cooldown_seconds: float = 30.0
    _last_reset_epoch: str = ""

    @classmethod
    def _schedule_sync_tier(cls, tier: TierKey, info: dict) -> None:
        async def _push() -> None:
            try:
                from app.utils.redis import get_redis_client
                r = await get_redis_client()
                if r is not None:
                    await r.hset(CB_REDIS_HASH_KEY, str(tier), json.dumps(info))
            except Exception:
                pass

        try:
            asyncio.get_running_loop().create_task(_push())
        except RuntimeError:
            pass

    @classmethod
    async def pull_shared_state(cls) -> None:
        """Pull shared circuit breaker state or cluster resets from Redis."""
        try:
            from app.utils.redis import get_redis_client
            r = await get_redis_client()
            if r is None:
                return
            epoch = await r.get(CB_RESET_EPOCH_KEY)
            epoch_str = str(epoch or "")
            if epoch_str and epoch_str != cls._last_reset_epoch:
                cls._tier_data.clear()
                cls._last_reset_epoch = epoch_str
                return
            raw_map = await r.hgetall(CB_REDIS_HASH_KEY)
            if not raw_map:
                return
            for raw_k, raw_v in raw_map.items():
                try:
                    parsed = json.loads(raw_v)
                except Exception:
                    continue
                if not isinstance(parsed, dict):
                    continue
                k: TierKey = int(raw_k) if str(raw_k).isdigit() else str(raw_k)
                local = cls._tier_data.get(k)
                if local is None or float(parsed.get("last_state_change", 0.0)) > float(local.get("last_state_change", 0.0)):
                    cls._tier_data[k] = parsed
        except Exception:
            pass

    @classmethod
    async def reset_all_shared(cls) -> None:
        """Clear local and shared Redis circuit breakers across all containers."""
        cls._tier_data.clear()
        epoch_val = str(time.time())
        cls._last_reset_epoch = epoch_val
        try:
            from app.utils.redis import get_redis_client
            r = await get_redis_client()
            if r is not None:
                await r.delete(CB_REDIS_HASH_KEY)
                await r.set(CB_RESET_EPOCH_KEY, epoch_val)
        except Exception:
            pass

    @classmethod
    def _get_tier_info(cls, tier: TierKey) -> dict:
        if tier not in cls._tier_data:
            cls._tier_data[tier] = {
                "state": "CLOSED",
                "failure_count": 0,
                "last_state_change": 0.0,
                "cooldown": cls._default_cooldown_seconds,
            }
        return cls._tier_data[tier]

    @classmethod
    def is_tier_available(cls, tier: TierKey) -> bool:
        info = cls._get_tier_info(tier)
        now = time.time()
        if info["state"] == "OPEN":
            if now - info["last_state_change"] >= info["cooldown"]:
                info["state"] = "HALF_OPEN"
                info["last_state_change"] = now
                cls._schedule_sync_tier(tier, dict(info))
                logger.info(f"Tier {tier} Circuit Breaker switched to HALF_OPEN trial state.")
                return True
            return False
        return True

    @classmethod
    def record_tier_failure(
        cls,
        tier: TierKey,
        is_rate_limit: bool = False,
        error: str = "",
        cooldown_seconds: Optional[float] = None,
    ):
        info = cls._get_tier_info(tier)
        info["failure_count"] += 1
        info["last_state_change"] = time.time()
        if cooldown_seconds is not None:
            info["cooldown"] = float(cooldown_seconds)
        if is_rate_limit or info["failure_count"] >= 2:
            if info["state"] != "OPEN":
                logger.warning(
                    f"Tier {tier} Circuit Breaker TRIPPED to OPEN. "
                    f"Fast-failing to next tier for {info['cooldown']}s. Error: {error[:60]}"
                )
            info["state"] = "OPEN"
        cls._schedule_sync_tier(tier, dict(info))

    @classmethod
    def record_tier_success(cls, tier: TierKey):
        info = cls._get_tier_info(tier)
        if info["state"] != "CLOSED":
            logger.info(f"Tier {tier} Circuit Breaker successfully recovered and reset to CLOSED.")
        info["failure_count"] = 0
        info["state"] = "CLOSED"
        info["cooldown"] = cls._default_cooldown_seconds
        cls._schedule_sync_tier(tier, dict(info))

    @classmethod
    def is_any_tier_available(cls, tiers: list[TierKey]) -> bool:
        return any(cls.is_tier_available(t) for t in tiers)

    # =========================================================================
    # BACKWARD COMPATIBILITY HELPERS (FORWARD TO TIER 1)
    # =========================================================================

    @classmethod
    def is_available(cls) -> bool:
        return cls.is_tier_available(1)

    @classmethod
    def record_failure(cls, error: str = ""):
        cls.record_tier_failure(1, is_rate_limit=False, error=error)

    @classmethod
    def record_success(cls):
        cls.record_tier_success(1)

    @classmethod
    def get_status(cls, tier: int = 1) -> dict:
        info = cls._get_tier_info(tier)
        return {
            "tier": tier,
            "state": info["state"],
            "failure_count": info["failure_count"],
            "is_available": cls.is_tier_available(tier),
            "cooldown_seconds": info["cooldown"],
        }

