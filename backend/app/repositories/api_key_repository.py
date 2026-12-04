from datetime import datetime
from typing import Any
from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.api_key_model import PublicApiKey
from app.repositories.base_repository import BaseRepository


class ApiKeyRepository(BaseRepository[PublicApiKey]):
    """Async repository encapsulating public API key persistence and usage counters."""

    def __init__(self, session: AsyncSession):
        super().__init__(session, PublicApiKey)

    async def get_by_unique_key(self, **kwargs: Any) -> PublicApiKey | None:
        key_hash = kwargs.get("key_hash")
        if not key_hash:
            return None
        return await self.get_by_hash(str(key_hash))

    async def get_by_hash(self, key_hash: str) -> PublicApiKey | None:
        stmt = select(PublicApiKey).where(PublicApiKey.key_hash == key_hash)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_keys(self, limit: int = 50) -> list[PublicApiKey]:
        stmt = select(PublicApiKey).order_by(desc(PublicApiKey.created_at)).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_created_since(self, client_ip: str, since_dt: datetime) -> int:
        stmt = select(func.count(PublicApiKey.id)).where(
            PublicApiKey.created_by_ip == client_ip,
            PublicApiKey.created_at >= since_dt,
        )
        result = await self.session.execute(stmt)
        return int(result.scalar() or 0)

    async def record_usage(self, key_id: int, used_at: datetime) -> None:
        stmt = (
            update(PublicApiKey)
            .where(PublicApiKey.id == key_id)
            .values(
                request_count=PublicApiKey.request_count + 1,
                last_used_at=used_at,
            )
        )
        await self.session.execute(stmt)

    async def revoke(self, key_id: int) -> PublicApiKey | None:
        record = await self.get_by_id(key_id)
        if not record:
            return None
        record.is_active = False
        await self.session.flush()
        return record
