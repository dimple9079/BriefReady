"""Versions, collaborators, share links and webhooks."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Query, Response, status

from app.api.deps import DB, CurrentUser
from app.core.errors import ERROR_RESPONSES
from app.repositories import workspace as repo
from app.schemas.enums import MemberRole, WebhookEvent
from app.schemas.workspace import (
    MemberAdd,
    MemberOut,
    MemberUpdate,
    SharedProjectOut,
    ShareLinkCreate,
    ShareLinkOut,
    VersionCompare,
    VersionCreate,
    VersionDetail,
    VersionOut,
    WebhookCreate,
    WebhookDeliveryOut,
    WebhookOut,
    WebhookUpdate,
)
from app.services import collaboration_service as cs
from app.services import project_service as ps
from app.services import version_service as vs
from app.services import webhook_service as ws

versions = APIRouter(prefix="/api/v1/projects/{project_id}/versions", tags=["versions"], responses=ERROR_RESPONSES)
members = APIRouter(prefix="/api/v1/projects/{project_id}/members", tags=["collaboration"], responses=ERROR_RESPONSES)
shares = APIRouter(prefix="/api/v1/projects/{project_id}/share-links", tags=["collaboration"], responses=ERROR_RESPONSES)
shared = APIRouter(prefix="/api/v1/shared", tags=["collaboration"], responses=ERROR_RESPONSES)
hooks = APIRouter(prefix="/api/v1/projects/{project_id}/webhooks", tags=["webhooks"], responses=ERROR_RESPONSES)


# ------------------------------------------------------------------ versions


@versions.get("", response_model=list[VersionOut])
async def list_versions(project_id: str, db: DB, user: CurrentUser) -> list[VersionOut]:
    p, _ = await ps.get_project(db, user, project_id)
    return [vs.version_out(v) for v in await repo.versions(db, p.id)]


@versions.post("", response_model=VersionOut, status_code=status.HTTP_201_CREATED, summary="Save the current state as a new version")
async def create_version(project_id: str, body: VersionCreate, db: DB, user: CurrentUser, background: BackgroundTasks) -> VersionOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    v = await vs.create_version(db, user, p, body.label)
    await db.commit()
    background.add_task(ws.dispatch, p.id, WebhookEvent.version_created, {"number": v.number, "label": v.label})
    return vs.version_out(v)


@versions.get("/compare", response_model=VersionCompare)
async def compare_versions(project_id: str, db: DB, user: CurrentUser, from_version: int = Query(alias="from", ge=1),
                           to_version: int = Query(alias="to", ge=1)) -> VersionCompare:
    p, _ = await ps.get_project(db, user, project_id)
    return await vs.compare_versions(db, p, from_version, to_version)


@versions.get("/{number}", response_model=VersionDetail)
async def get_version(project_id: str, number: int, db: DB, user: CurrentUser) -> VersionDetail:
    p, _ = await ps.get_project(db, user, project_id)
    return vs.version_detail(await vs.get_version(db, p, number))


# ------------------------------------------------------------------ members


@members.get("", response_model=list[MemberOut])
async def list_members(project_id: str, db: DB, user: CurrentUser) -> list[MemberOut]:
    p, _ = await ps.get_project(db, user, project_id)
    return await cs.list_members(db, p)


@members.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
async def add_member(project_id: str, body: MemberAdd, db: DB, user: CurrentUser) -> MemberOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    return await cs.add_member(db, p, body.email, body.role)


@members.patch("/{user_id}", response_model=MemberOut)
async def update_member(project_id: str, user_id: str, body: MemberUpdate, db: DB, user: CurrentUser) -> MemberOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    return await cs.update_member(db, p, user_id, body.role)


@members.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a collaborator (owner) or leave the project (self)")
async def remove_member(project_id: str, user_id: str, db: DB, user: CurrentUser) -> Response:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.viewer if user_id == user.id else MemberRole.owner)
    await cs.remove_member(db, p, user, user_id)
    return Response(status_code=204)


# ------------------------------------------------------------------ share links


@shares.get("", response_model=list[ShareLinkOut])
async def list_share_links(project_id: str, db: DB, user: CurrentUser) -> list[ShareLinkOut]:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    return [cs.share_out(s) for s in await repo.share_links(db, p.id)]


@shares.post("", response_model=ShareLinkOut, status_code=status.HTTP_201_CREATED, summary="Create a read-only share link (token shown once)")
async def create_share_link(project_id: str, body: ShareLinkCreate, db: DB, user: CurrentUser) -> ShareLinkOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    return await cs.create_share_link(db, p, user, body.expires_in_days)


@shares.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_share_link(project_id: str, link_id: str, db: DB, user: CurrentUser) -> Response:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.editor)
    await cs.revoke_share_link(db, p, link_id)
    return Response(status_code=204)


@shared.get("/{token}", response_model=SharedProjectOut, summary="Read-only shared project view (no account required)")
async def get_shared(token: str, db: DB) -> SharedProjectOut:
    return await cs.shared_view(db, token)


# ------------------------------------------------------------------ webhooks


@hooks.get("", response_model=list[WebhookOut])
async def list_webhooks(project_id: str, db: DB, user: CurrentUser) -> list[WebhookOut]:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    return [ws.webhook_out(w) for w in await repo.webhooks(db, p.id)]


@hooks.post("", response_model=WebhookOut, status_code=status.HTTP_201_CREATED, summary="Register a webhook (signing secret shown once)")
async def create_webhook(project_id: str, body: WebhookCreate, db: DB, user: CurrentUser) -> WebhookOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    return await ws.create(db, p, body)


@hooks.patch("/{webhook_id}", response_model=WebhookOut)
async def update_webhook(project_id: str, webhook_id: str, body: WebhookUpdate, db: DB, user: CurrentUser) -> WebhookOut:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    return await ws.update(db, p, webhook_id, body)


@hooks.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(project_id: str, webhook_id: str, db: DB, user: CurrentUser) -> Response:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    await ws.delete(db, p, webhook_id)
    return Response(status_code=204)


@hooks.post("/{webhook_id}/test", status_code=status.HTTP_202_ACCEPTED, summary="Send a webhook.test event")
async def test_webhook(project_id: str, webhook_id: str, db: DB, user: CurrentUser, background: BackgroundTasks) -> dict:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    await ws._get(db, p, webhook_id)
    background.add_task(ws.dispatch, p.id, WebhookEvent.webhook_test, {"message": "BriefReady webhook test"}, webhook_id)
    return {"status": "queued"}


@hooks.get("/{webhook_id}/deliveries", response_model=list[WebhookDeliveryOut])
async def list_deliveries(project_id: str, webhook_id: str, db: DB, user: CurrentUser) -> list[WebhookDeliveryOut]:
    p, _ = await ps.get_project(db, user, project_id, MemberRole.owner)
    return await ws.list_deliveries(db, p, webhook_id)
