import time
from app.utils.logger import get_logger

logger = get_logger("agents.llm_circuit_breaker")


class LLMCircuitBreaker:
    """
    Enterprise Per-Tier Circuit Breaker protecting inference pipeline from LLM 429 quota exhaustion and timeouts.
    
    States per Tier:
      - CLOSED: Normal operation. Requests dispatch to this tier.
      - OPEN: Tripped after 429 rate limit or consecutive errors. Fast-fails (0.0001s) directly to next fallback tier.
      - HALF_OPEN: Cooldown expired (30s). Dispatches 1 trial probe to check if quota has refreshed.
    """

    _tier_data: dict[int, dict] = {}
    _default_cooldown_seconds: float = 30.0

    @classmethod
    def _get_tier_info(cls, tier: int) -> dict:
        if tier not in cls._tier_data:
            cls._tier_data[tier] = {
                "state": "CLOSED",
                "failure_count": 0,
                "last_state_change": 0.0,
                "cooldown": cls._default_cooldown_seconds,
            }
        return cls._tier_data[tier]

    @classmethod
    def is_tier_available(cls, tier: int) -> bool:
        info = cls._get_tier_info(tier)
        now = time.time()
        if info["state"] == "OPEN":
            if now - info["last_state_change"] >= info["cooldown"]:
                info["state"] = "HALF_OPEN"
                info["last_state_change"] = now
                logger.info(f"Tier {tier} Circuit Breaker switched to HALF_OPEN trial state.")
                return True
            return False
        return True

    @classmethod
    def record_tier_failure(cls, tier: int, is_rate_limit: bool = False, error: str = ""):
        info = cls._get_tier_info(tier)
        info["failure_count"] += 1
        info["last_state_change"] = time.time()
        # 429 rate limit trips immediately to protect token quota
        if is_rate_limit or info["failure_count"] >= 2:
            if info["state"] != "OPEN":
                logger.warning(
                    f"Tier {tier} Circuit Breaker TRIPPED to OPEN. "
                    f"Fast-failing to next tier for {info['cooldown']}s. Error: {error[:60]}"
                )
            info["state"] = "OPEN"

    @classmethod
    def record_tier_success(cls, tier: int):
        info = cls._get_tier_info(tier)
        if info["state"] != "CLOSED":
            logger.info(f"Tier {tier} Circuit Breaker successfully recovered and reset to CLOSED.")
        info["failure_count"] = 0
        info["state"] = "CLOSED"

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

