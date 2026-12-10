"""Collaborators (owner / editor / viewer) and read-only share links."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Conflict, NotFound, Unprocessable
from app.core.security import new_token, sha256_hex
from app.models import Project, ProjectMember, ShareLink, User
from app.repositories import workspace as repo
from app.schemas.enums import MemberRole
from app.schemas.workspace import MemberOut, SharedProjectOut, ShareLinkOut
from app.services import project_service as ps


def member_out(m: ProjectMember, u: User) -> MemberOut:
    return MemberOut(user_id=u.id, email=u.email, display_name=u.display_name, role=MemberRole(m.role), added_at=m.created_at)


async def list_members(db: AsyncSession, p: Project) -> list[MemberOut]:
    return [member_out(m, u) for m, u in await repo.members(db, p.id)]


async def add_member(db: AsyncSession, p: Project, email: str, role: MemberRole) -> MemberOut:
    if role == MemberRole.owner:
        raise Unprocessable("A project has exactly one owner; add collaborators as editor or viewer.", code="invalid_role")
    u = await repo.user_by_email(db, email)
    if u is None or u.is_demo:
        raise NotFound("No registered user with this email. Ask them to create an account first.", code="user_not_found")
    if await repo.membership(db, p.id, u.id):
        raise Conflict("This user is already a collaborator.", code="already_member")
    m = ProjectMember(project_id=p.id, user_id=u.id, role=role.value)
    db.add(m)
    await db.commit()
    await db.refresh(m)
    return member_out(m, u)


async def update_member(db: AsyncSession, p: Project, user_id: str, role: MemberRole) -> MemberOut:
    m = await repo.membership(db, p.id, user_id)
    if m is None:
        raise NotFound("Collaborator not found.")
    if user_id == p.owner_id or role == MemberRole.owner:
        raise Unprocessable("The owner's role cannot be changed, and ownership cannot be assigned here.", code="invalid_role")
    m.role = role.value
    await db.commit()
    u = await repo.user_by_id(db, user_id)
    assert u is not None
    return member_out(m, u)


async def remove_member(db: AsyncSession, p: Project, actor: User, user_id: str) -> None:
    m = await repo.membership(db, p.id, user_id)
    if m is None:
        raise NotFound("Collaborator not found.")
    if user_id == p.owner_id:
        raise Unprocessable("The owner cannot be removed. Delete the project instead.", code="invalid_role")
    _ = actor
    await db.delete(m)
    await db.commit()


def share_out(s: ShareLink, token: str | None = None) -> ShareLinkOut:
    return ShareLinkOut(id=s.id, token_prefix=s.token_prefix, token=token, url_path=f"/api/v1/shared/{token}" if token else None,
                        expires_at=s.expires_at, revoked=s.revoked, access_count=s.access_count, created_at=s.created_at)


async def create_share_link(db: AsyncSession, p: Project, user: User, days: int | None) -> ShareLinkOut:
    token = new_token(32)
    days = days or get_settings().share_link_default_days
    s = ShareLink(project_id=p.id, token_hash=sha256_hex(token), token_prefix=token[:8], created_by=user.id,
                  expires_at=datetime.now(UTC) + timedelta(days=days))
    db.add(s)
    await db.commit()
    await db.refresh(s)
    return share_out(s, token)


async def revoke_share_link(db: AsyncSession, p: Project, link_id: str) -> None:
    s = await db.get(ShareLink, link_id)
    if s is None or s.project_id != p.id:
        raise NotFound("Share link not found.")
    s.revoked = True
    await db.commit()


async def shared_view(db: AsyncSession, token: str) -> SharedProjectOut:
    s = await repo.share_link_by_hash(db, sha256_hex(token))
    now = datetime.now(UTC)
    exp = s.expires_at if s and s.expires_at else None
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if s is None or s.revoked or (exp is not None and exp < now):
        raise NotFound("This share link is invalid or has expired.", code="share_link_invalid")
    p = await db.get(Project, s.project_id)
    if p is None:
        raise NotFound("This share link is invalid or has expired.", code="share_link_invalid")
    s.access_count += 1
    await db.commit()
    state = await ps.current_state(db, p)
    brief = (await ps.project_brief(db, p, None, include_markdown=False)).brief if state else None
    return SharedProjectOut(
        project={"id": p.id, "name": p.name, "description": p.description, "project_type": p.project_type, "tone": p.tone},
        messages=await ps.load_messages(db, p.id), findings=state.findings if state else [], questions=state.questions if state else [],
        checklist=ps.checklist_out(await repo.checklist(db, p.id)), coverage=state.coverage if state else None, brief=brief,
    )
