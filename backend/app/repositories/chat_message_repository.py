from datetime import timedelta
from typing import Any
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.base import utc_now
from app.models.chat_message_model import ChatMessage
from app.repositories.base_repository import BaseRepository


class ChatMessageRepository(BaseRepository[ChatMessage]):
    """Async repository for multi-turn chat turns with strict 15-minute TTL."""

    def __init__(self, session: AsyncSession):
        super().__init__(session, ChatMessage)

    async def get_by_unique_key(self, **kwargs: Any) -> ChatMessage | None:
        entity_id = kwargs.get("id")
        if entity_id is None:
            return None
        return await self.get_by_id(int(entity_id))

    async def get_recent_by_session(
        self,
        session_id: str,
        limit: int = 16,
        ttl_minutes: int = 15,
    ) -> list[ChatMessage]:
        """Returns chronological recent messages inside the active TTL window."""
        cutoff = utc_now() - timedelta(minutes=ttl_minutes)
        stmt = (
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .where(ChatMessage.created_at >= cutoff)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        rows = list(result.scalars().all())
        rows.reverse()
        return rows

    async def append_turn_pair(
        self,
        session_id: str,
        scope: str,
        user_content: str,
        assistant_content: str,
        persona: str | None = None,
        ticker: str | None = None,
    ) -> None:
        """Persists user prompt and AI reply atomically within the caller transaction."""
        self.session.add(
            ChatMessage(
                session_id=session_id,
                scope=scope,
                role="user",
                persona=persona,
                ticker=ticker,
                content=user_content,
            )
        )
        self.session.add(
            ChatMessage(
                session_id=session_id,
                scope=scope,
                role="assistant",
                persona=persona,
                ticker=ticker,
                content=assistant_content,
            )
        )
        await self.session.flush()

    async def prune_expired(self, ttl_minutes: int = 15) -> int:
        """Deletes rows older than ttl_minutes across sessions to keep storage bounded."""
        cutoff = utc_now() - timedelta(minutes=ttl_minutes)
        stmt = delete(ChatMessage).where(ChatMessage.created_at < cutoff)
        res = await self.session.execute(stmt)
        return int(res.rowcount or 0)
