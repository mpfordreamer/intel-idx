"""Async PostgreSQL repository for Super Admin user management, audit logs, and runtime configs."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import case, delete, desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin_model import AdminAuditLog, SystemRuntimeConfig
from app.models.auth_model import AuthAccount


class AdminRepository:
    """Encapsulates asyncpg database operations for Super Admin terminal."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_counts(self) -> Dict[str, int]:
        stmt = select(
            func.count(AuthAccount.id),
            func.coalesce(func.sum(case((AuthAccount.is_active.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(case((AuthAccount.email_verified.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(case((AuthAccount.role == "admin", 1), else_=0)), 0),
        )
        row = (await self.session.execute(stmt)).one()
        return {
            "total": int(row[0] or 0),
            "active": int(row[1] or 0),
            "verified": int(row[2] or 0),
            "admins": int(row[3] or 0),
        }

    async def list_users(
        self,
        *,
        search: Optional[str] = None,
        role: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AuthAccount]:
        stmt = select(AuthAccount)
        if search and search.strip():
            pattern = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(AuthAccount.username).like(pattern),
                    func.lower(func.coalesce(AuthAccount.email, "")).like(pattern),
                    func.lower(AuthAccount.full_name).like(pattern),
                )
            )
        if role and role.strip().lower() not in ("", "all"):
            stmt = stmt.where(func.lower(AuthAccount.role) == role.strip().lower())
        if status_filter and status_filter.strip().lower() not in ("", "all"):
            sf = status_filter.strip().lower()
            if sf == "active":
                stmt = stmt.where(AuthAccount.is_active.is_(True))
            elif sf == "inactive":
                stmt = stmt.where(AuthAccount.is_active.is_(False))
            elif sf == "unverified":
                stmt = stmt.where(AuthAccount.email_verified.is_(False))

        stmt = stmt.order_by(desc(AuthAccount.last_login_at.is_not(None)), desc(AuthAccount.last_login_at), AuthAccount.id).offset(offset).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_user_by_id(self, account_id: int) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.id == account_id).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def update_user_fields(
        self,
        account_id: int,
        *,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        email_verified: Optional[bool] = None,
        updated_at: datetime,
    ) -> Optional[AuthAccount]:
        values: Dict[str, Any] = {"updated_at": updated_at}
        if role is not None:
            values["role"] = role.strip().lower()
        if is_active is not None:
            values["is_active"] = bool(is_active)
        if email_verified is not None:
            values["email_verified"] = bool(email_verified)
        await self.session.execute(
            update(AuthAccount).where(AuthAccount.id == account_id).values(**values)
        )
        return await self.get_user_by_id(account_id)

    async def delete_user(self, account_id: int) -> int:
        res = await self.session.execute(delete(AuthAccount).where(AuthAccount.id == account_id))
        return int(res.rowcount or 0)

    async def insert_audit_log(
        self,
        *,
        category: str,
        action: str,
        actor_username: Optional[str] = None,
        target_identifier: Optional[str] = None,
        ip_address: str = "127.0.0.1",
        status: str = "info",
        detail_text: Optional[str] = None,
        detail_json: Optional[Dict[str, Any]] = None,
    ) -> AdminAuditLog:
        row = AdminAuditLog(
            category=category[:24],
            action=action[:80],
            actor_username=actor_username[:64] if actor_username else None,
            target_identifier=target_identifier[:120] if target_identifier else None,
            ip_address=(ip_address or "127.0.0.1")[:64],
            status=status[:24],
            detail_text=detail_text,
            detail_json=detail_json,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def count_recent_audit_logs(self, hours: int = 24) -> int:
        since = datetime.now(timezone.utc) - timedelta(hours=hours)
        stmt = select(func.count(AdminAuditLog.id)).where(AdminAuditLog.created_at >= since)
        return int((await self.session.execute(stmt)).scalar() or 0)

    async def list_audit_logs(
        self,
        *,
        category: Optional[str] = None,
        actor: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
    ) -> List[AdminAuditLog]:
        stmt = select(AdminAuditLog)
        if category and category.strip().lower() not in ("", "all"):
            stmt = stmt.where(func.lower(AdminAuditLog.category) == category.strip().lower())
        if actor and actor.strip():
            low_actor = actor.strip().lower()
            stmt = stmt.where(
                or_(
                    func.lower(func.coalesce(AdminAuditLog.actor_username, "")) == low_actor,
                    func.lower(func.coalesce(AdminAuditLog.target_identifier, "")) == low_actor,
                )
            )
        if search and search.strip():
            pattern = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(AdminAuditLog.action).like(pattern),
                    func.lower(func.coalesce(AdminAuditLog.actor_username, "")).like(pattern),
                    func.lower(func.coalesce(AdminAuditLog.target_identifier, "")).like(pattern),
                    func.lower(func.coalesce(AdminAuditLog.detail_text, "")).like(pattern),
                    func.lower(AdminAuditLog.ip_address).like(pattern),
                )
            )
        stmt = stmt.order_by(desc(AdminAuditLog.created_at), desc(AdminAuditLog.id)).limit(limit)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def list_user_audit_logs(
        self, *, username: str, email: Optional[str] = None, limit: int = 50
    ) -> List[AdminAuditLog]:
        low_u = username.strip().lower()
        conds = [
            func.lower(func.coalesce(AdminAuditLog.actor_username, "")) == low_u,
            func.lower(func.coalesce(AdminAuditLog.target_identifier, "")) == low_u,
        ]
        if email and email.strip():
            low_e = email.strip().lower()
            conds.append(func.lower(func.coalesce(AdminAuditLog.target_identifier, "")) == low_e)
        stmt = (
            select(AdminAuditLog)
            .where(or_(*conds))
            .order_by(desc(AdminAuditLog.created_at), desc(AdminAuditLog.id))
            .limit(limit)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def get_runtime_config(self, config_key: str) -> Optional[SystemRuntimeConfig]:
        stmt = select(SystemRuntimeConfig).where(SystemRuntimeConfig.config_key == config_key).limit(1)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def upsert_runtime_config(
        self,
        *,
        config_key: str,
        config_json: Dict[str, Any],
        updated_by: str,
        updated_at: datetime,
    ) -> SystemRuntimeConfig:
        row = await self.get_runtime_config(config_key)
        if row is None:
            row = SystemRuntimeConfig(
                config_key=config_key,
                config_json=config_json,
                updated_by=updated_by,
                updated_at=updated_at,
            )
            self.session.add(row)
        else:
            row.config_json = config_json
            row.updated_by = updated_by
            row.updated_at = updated_at
        await self.session.flush()
        return row
