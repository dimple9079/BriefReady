from __future__ import annotations

from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Unauthorized
from app.core.security import decode_access_token
from app.db.session import get_db
from app.engines.llm.base import LLMProvider
from app.models import User
from app.repositories import workspace as repo

bearer = HTTPBearer(auto_error=False, description="JWT from /api/v1/auth/login, /register or /demo")

DB = Annotated[AsyncSession, Depends(get_db)]


async def current_user(db: DB, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise Unauthorized("Authentication required.", code="not_authenticated")
    try:
        claims = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise Unauthorized("Session expired. Please sign in again.", code="token_expired") from exc
    except jwt.PyJWTError as exc:
        raise Unauthorized("Invalid access token.", code="invalid_token") from exc
    user = await repo.user_by_id(db, str(claims.get("sub")))
    if user is None or not user.is_active:
        raise Unauthorized("Invalid access token.", code="invalid_token")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def llm_override(request: Request) -> LLMProvider | None:
    """Tests (and future admin tooling) may inject a provider via app.state.llm_provider."""
    return getattr(request.app.state, "llm_provider", None)


LLMOverride = Annotated[LLMProvider | None, Depends(llm_override)]
