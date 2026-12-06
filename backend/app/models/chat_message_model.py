from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class ChatMessage(Base):
    """Stores ephemeral 15-minute multi-turn chat history per browser session."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        Index("ix_chat_messages_session_created", "session_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(24), default="market", nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    persona: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ticker: Mapped[str | None] = mapped_column(String(24), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    def to_dict(self) -> dict[str, str | None]:
        return {
            "session_id": self.session_id,
            "scope": self.scope,
            "role": self.role,
            "persona": self.persona,
            "ticker": self.ticker,
            "content": self.content,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
