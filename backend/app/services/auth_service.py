"""Accounts: registration, login, demo access."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Conflict, Forbidden, Unauthorized
from app.core.security import create_access_token, hash_password, new_token, verify_password
from app.models import User
from app.repositories import workspace as repo
from app.schemas.workspace import TokenResponse, UserOut

# Constant-time-ish dummy check so unknown emails take as long as wrong passwords.
_DUMMY_HASH: str | None = None


def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, display_name=u.display_name, is_demo=u.is_demo, created_at=u.created_at)


def _token(u: User, demo_project_id: str | None = None) -> TokenResponse:
    tok, exp = create_access_token(u.id, is_demo=u.is_demo, minutes=180 if u.is_demo else None)
    return TokenResponse(access_token=tok, expires_at=exp, user=user_out(u), demo_project_id=demo_project_id)


async def register(db: AsyncSession, email: str, password: str, display_name: str) -> TokenResponse:
    if await repo.user_by_email(db, email):
        raise Conflict("An account with this email already exists.", code="email_taken")
    u = User(email=email.lower(), display_name=display_name.strip(), password_hash=hash_password(password))
    db.add(u)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise Conflict("An account with this email already exists.", code="email_taken") from exc
    return _token(u)


async def login(db: AsyncSession, email: str, password: str) -> TokenResponse:
    global _DUMMY_HASH
    u = await repo.user_by_email(db, email)
    if u is None or u.is_demo:
        if _DUMMY_HASH is None:
            _DUMMY_HASH = hash_password("dummy-password")
        verify_password(password, _DUMMY_HASH)
        raise Unauthorized("Invalid email or password.", code="invalid_credentials")
    if not verify_password(password, u.password_hash):
        raise Unauthorized("Invalid email or password.", code="invalid_credentials")
    if not u.is_active:
        raise Forbidden("Account is disabled.", code="account_disabled")
    return _token(u)


async def demo(db: AsyncSession) -> TokenResponse:
    """Instant Demo: an isolated, passwordless demo account seeded with a sample project."""
    if not get_settings().demo_access_enabled:
        raise Forbidden("Demo access is disabled.", code="demo_disabled")
    from app.services import project_service  # local import avoids a cycle

    u = User(email=f"demo-{new_token(9).lower().replace('_', '').replace('-', '')}@demo.briefready.local", display_name="Demo user", is_demo=True)
    db.add(u)
    await db.flush()
    project = await project_service.seed_demo_project(db, u)
    await db.commit()
    return _token(u, demo_project_id=project.id)
