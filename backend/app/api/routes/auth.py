from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import DB, CurrentUser
from app.core.errors import ERROR_RESPONSES
from app.schemas.workspace import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services import auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"], responses=ERROR_RESPONSES)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: DB) -> TokenResponse:
    return await auth_service.register(db, body.email, body.password, body.display_name)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: DB) -> TokenResponse:
    return await auth_service.login(db, body.email, body.password)


@router.post("/demo", response_model=TokenResponse, status_code=status.HTTP_201_CREATED,
             summary="Instant Demo: passwordless demo account with a pre-analysed sample project (rules-only, no API key needed)")
async def demo(db: DB) -> TokenResponse:
    return await auth_service.demo(db)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> UserOut:
    return auth_service.user_out(user)
