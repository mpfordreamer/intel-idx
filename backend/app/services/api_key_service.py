from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import time
from typing import Any
from app.config import get_settings
from app.models.api_key_model import PublicApiKey
from app.repositories.api_key_repository import ApiKeyRepository
from app.utils.db_session import async_session_factory
from app.utils.logger import get_logger
from app.utils.redis import get_redis_client

logger = get_logger("services.api_key")
settings = get_settings()

_MAX_KEYS_PER_IP_PER_HOUR = 15
_IN_MEM_RATE_BUCKETS: dict[str, tuple[int, float]] = {}


def _hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _serialize_key(record: PublicApiKey) -> dict[str, Any]:
    return {
        "id": record.id,
        "name": record.name,
        "key_prefix": record.key_prefix,
        "scopes": [s.strip() for s in record.scopes.split(",") if s.strip()],
        "rate_limit_rpm": record.rate_limit_rpm,
        "request_count": record.request_count,
        "is_active": record.is_active,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "last_used_at": record.last_used_at.isoformat() if record.last_used_at else None,
    }


class ApiKeyService:
    """Issues, verifies, rate-limits, and revokes self-service developer API keys."""

    async def create_key(
        self,
        name: str,
        client_ip: str | None = None,
        scopes: str = "read:market,post:chat",
    ) -> dict[str, Any]:
        clean_name = (name or "").strip()[:80] or "Public Developer Key"
        since_dt = datetime.now(timezone.utc) - timedelta(hours=1)

        async with async_session_factory() as session:
            async with session.begin():
                repo = ApiKeyRepository(session)
                if client_ip:
                    recent_count = await repo.count_created_since(client_ip, since_dt)
                    if recent_count >= _MAX_KEYS_PER_IP_PER_HOUR:
                        raise ValueError("Hourly API key creation quota reached for this IP address")

                raw_key = f"idx_live_{secrets.token_urlsafe(24)}"
                record = PublicApiKey(
                    name=clean_name,
                    key_prefix=raw_key[:16],
                    key_hash=_hash_key(raw_key),
                    scopes=scopes,
                    rate_limit_rpm=60,
                    created_by_ip=client_ip,
                )
                session.add(record)
                await session.flush()
                payload = _serialize_key(record)

        # Plaintext token is returned only once upon creation and never persisted raw.
        payload["api_key"] = raw_key
        return payload

    async def list_keys(self, limit: int = 50) -> list[dict[str, Any]]:
        async with async_session_factory() as session:
            repo = ApiKeyRepository(session)
            records = await repo.list_keys(limit=limit)
            return [_serialize_key(r) for r in records]

    async def get_key_owner_info(self, key_id: int) -> tuple[bool, str | None]:
        async with async_session_factory() as session:
            record = await ApiKeyRepository(session).get_by_id(key_id)
            if not record:
                return False, None
            return True, record.created_by_ip

    async def revoke_key(self, key_id: int) -> dict[str, Any] | None:
        async with async_session_factory() as session:
            async with session.begin():
                repo = ApiKeyRepository(session)
                record = await repo.revoke(key_id)
                if not record:
                    return None
                return _serialize_key(record)

    async def _check_rate_limit(self, bucket_id: str, rpm_limit: int) -> tuple[bool, int]:
        redis = await get_redis_client()
        minute_window = int(time.time() // 60)
        redis_key = f"rl:apikey:{bucket_id}:{minute_window}"

        if redis is not None:
            try:
                count = await redis.incr(redis_key)
                if count == 1:
                    await redis.expire(redis_key, 70)
                remaining = max(0, rpm_limit - int(count))
                return int(count) <= rpm_limit, remaining
            except Exception as exc:
                logger.debug(f"Redis rate-limit fallback active: {exc}")

        now = time.time()
        current_count, reset_at = _IN_MEM_RATE_BUCKETS.get(bucket_id, (0, now + 60.0))
        if now >= reset_at:
            current_count = 0
            reset_at = now + 60.0
        current_count += 1
        _IN_MEM_RATE_BUCKETS[bucket_id] = (current_count, reset_at)
        remaining = max(0, rpm_limit - current_count)
        return current_count <= rpm_limit, remaining

    async def verify_and_track(self, raw_key: str) -> dict[str, Any]:
        token = (raw_key or "").strip()
        if not token:
            return {"valid": False, "allowed": False, "status_code": 401, "detail": "Missing API key"}

        if settings.API_KEY_SECRET and secrets.compare_digest(token, settings.API_KEY_SECRET):
            allowed, remaining = await self._check_rate_limit("master_env_key", 600)
            return {
                "valid": True,
                "allowed": allowed,
                "status_code": 200 if allowed else 429,
                "limit": 600,
                "remaining": remaining,
                "key_prefix": "env_master_key",
                "name": "System Master Key",
            }

        key_hash = _hash_key(token)
        now_utc = datetime.now(timezone.utc)
        record_meta: dict[str, Any] | None = None

        async with async_session_factory() as session:
            async with session.begin():
                repo = ApiKeyRepository(session)
                record = await repo.get_by_hash(key_hash)
                if not record or not record.is_active:
                    return {
                        "valid": False,
                        "allowed": False,
                        "status_code": 401,
                        "detail": "Invalid or revoked API key",
                    }
                allowed, remaining = await self._check_rate_limit(key_hash, record.rate_limit_rpm)
                if allowed:
                    await repo.record_usage(record.id, now_utc)
                record_meta = {
                    "valid": True,
                    "allowed": allowed,
                    "status_code": 200 if allowed else 429,
                    "limit": record.rate_limit_rpm,
                    "remaining": remaining,
                    "id": record.id,
                    "name": record.name,
                    "key_prefix": record.key_prefix,
                    "request_count": record.request_count + (1 if allowed else 0),
                }
                if not allowed:
                    record_meta["detail"] = "Rate limit exceeded (60 req/min). Retry shortly."

        return record_meta
