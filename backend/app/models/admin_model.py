"""SQLAlchemy models for persistent Super Admin audit logs and runtime AI setup configuration."""

from datetime import datetime, timezone
from typing import Any, Dict
from sqlalchemy import DateTime, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class AdminAuditLog(Base):
    """Stores persistent authentication security events and Super Admin actions."""

    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        Index("ix_admin_audit_logs_created", "created_at"),
        Index("ix_admin_audit_logs_actor_created", "actor_username", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(24), default="auth", index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    actor_username: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    target_identifier: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    ip_address: Mapped[str] = mapped_column(String(64), default="127.0.0.1", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="info", nullable=False)
    detail_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail_json: Mapped[Dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SystemRuntimeConfig(Base):
    """Stores cluster-wide persistent runtime settings (e.g. AI routing & model overrides)."""

    __tablename__ = "system_runtime_configs"

    config_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)
    updated_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
