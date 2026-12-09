"""Async PostgreSQL repository for `auth_accounts` CRUD without business logic."""

from datetime import datetime
from typing import Optional
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_model import AuthAccount


class AuthRepository:
    """Encapsulates asyncpg queries for web user accounts."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, account_id: int) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.id == account_id).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_username(self, username: str) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.username == username.strip().lower()).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.email == email.strip().lower()).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_phone(self, phone_number: str) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.phone_number == phone_number).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_verification_token_hash(self, token_hash: str) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.verification_token_hash == token_hash).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_reset_token_hash(self, token_hash: str) -> Optional[AuthAccount]:
        stmt = select(AuthAccount).where(AuthAccount.reset_token_hash == token_hash).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_by_identifier(self, identifier: str, normalized_phone: Optional[str] = None) -> Optional[AuthAccount]:
        ident = identifier.strip().lower()
        conditions = [AuthAccount.username == ident, AuthAccount.email == ident]
        if normalized_phone:
            conditions.append(AuthAccount.phone_number == normalized_phone)
        stmt = select(AuthAccount).where(or_(*conditions)).limit(1)
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def create_account(
        self,
        *,
        username: str,
        email: Optional[str],
        phone_number: Optional[str],
        full_name: str,
        password_hash: str,
        role: str = "member",
        is_active: bool = True,
        email_verified: bool = True,
    ) -> AuthAccount:
        row = AuthAccount(
            username=username.strip().lower(),
            email=email.strip().lower() if email else None,
            phone_number=phone_number,
            full_name=full_name.strip(),
            password_hash=password_hash,
            role=role,
            is_active=is_active,
            email_verified=email_verified,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def update_last_login(self, account_id: int, logged_in_at: datetime) -> None:
        await self.session.execute(
            update(AuthAccount)
            .where(AuthAccount.id == account_id)
            .values(last_login_at=logged_in_at)
        )

    async def update_profile(
        self,
        account_id: int,
        *,
        full_name: str,
        email: Optional[str],
        phone_number: Optional[str],
        updated_at: datetime,
    ) -> Optional[AuthAccount]:
        await self.session.execute(
            update(AuthAccount)
            .where(AuthAccount.id == account_id)
            .values(
                full_name=full_name,
                email=email,
                phone_number=phone_number,
                updated_at=updated_at,
            )
        )
        return await self.get_by_id(account_id)

    async def update_password_hash(
        self, account_id: int, *, password_hash: str, updated_at: datetime
    ) -> None:
        await self.session.execute(
            update(AuthAccount)
            .where(AuthAccount.id == account_id)
            .values(password_hash=password_hash, updated_at=updated_at)
        )
