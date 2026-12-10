"""Database queries for the workspace. No business rules live here."""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Analysis,
    ChecklistItem,
    FindingRecord,
    Project,
    ProjectMember,
    ProjectMessage,
    ProjectVersion,
    QuestionRecord,
    ShareLink,
    User,
    Webhook,
    WebhookDelivery,
)


async def user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(func.lower(User.email) == email.lower()))


async def user_by_id(db: AsyncSession, user_id: str) -> User | None:
    return await db.get(User, user_id)


async def membership(db: AsyncSession, project_id: str, user_id: str) -> ProjectMember | None:
    return await db.scalar(select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == user_id))


async def projects_for_user(db: AsyncSession, user_id: str) -> list[tuple[Project, str]]:
    rows = await db.execute(
        select(Project, ProjectMember.role).join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user_id).order_by(Project.updated_at.desc())
    )
    return [(p, r) for p, r in rows.all()]


async def messages(db: AsyncSession, project_id: str) -> list[ProjectMessage]:
    return list(await db.scalars(select(ProjectMessage).where(ProjectMessage.project_id == project_id).order_by(ProjectMessage.position)))


async def message_count(db: AsyncSession, project_id: str) -> int:
    return int(await db.scalar(select(func.count()).select_from(ProjectMessage).where(ProjectMessage.project_id == project_id)) or 0)


async def clear_messages(db: AsyncSession, project_id: str) -> None:
    await db.execute(delete(ProjectMessage).where(ProjectMessage.project_id == project_id))


async def message_counts(db: AsyncSession, project_ids: list[str]) -> dict[str, int]:
    if not project_ids:
        return {}
    rows = await db.execute(select(ProjectMessage.project_id, func.count()).where(ProjectMessage.project_id.in_(project_ids))
                            .group_by(ProjectMessage.project_id))
    return {pid: int(n) for pid, n in rows.all()}


async def latest_version_numbers(db: AsyncSession, project_ids: list[str]) -> dict[str, int]:
    if not project_ids:
        return {}
    rows = await db.execute(select(ProjectVersion.project_id, func.max(ProjectVersion.number))
                            .where(ProjectVersion.project_id.in_(project_ids)).group_by(ProjectVersion.project_id))
    return {pid: int(n or 0) for pid, n in rows.all()}


async def finding_data_for_analyses(db: AsyncSession, analysis_ids: list[str]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {a: [] for a in analysis_ids}
    if analysis_ids:
        for aid, data in (await db.execute(select(FindingRecord.analysis_id, FindingRecord.data)
                                           .where(FindingRecord.analysis_id.in_(analysis_ids)))).all():
            out[aid].append(data)
    return out


async def question_data_for_analyses(db: AsyncSession, analysis_ids: list[str]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {a: [] for a in analysis_ids}
    if analysis_ids:
        for aid, data in (await db.execute(select(QuestionRecord.analysis_id, QuestionRecord.data)
                                           .where(QuestionRecord.analysis_id.in_(analysis_ids)))).all():
            out[aid].append(data)
    return out


async def findings(db: AsyncSession, analysis_id: str) -> list[FindingRecord]:
    return list(await db.scalars(select(FindingRecord).where(FindingRecord.analysis_id == analysis_id).order_by(FindingRecord.position)))


async def finding(db: AsyncSession, analysis_id: str, key: str) -> FindingRecord | None:
    return await db.scalar(select(FindingRecord).where(FindingRecord.analysis_id == analysis_id, FindingRecord.finding_key == key))


async def questions(db: AsyncSession, analysis_id: str) -> list[QuestionRecord]:
    return list(await db.scalars(select(QuestionRecord).where(QuestionRecord.analysis_id == analysis_id).order_by(QuestionRecord.position)))


async def question(db: AsyncSession, analysis_id: str, key: str) -> QuestionRecord | None:
    return await db.scalar(select(QuestionRecord).where(QuestionRecord.analysis_id == analysis_id, QuestionRecord.question_key == key))


async def checklist(db: AsyncSession, project_id: str) -> list[ChecklistItem]:
    return list(await db.scalars(select(ChecklistItem).where(ChecklistItem.project_id == project_id).order_by(ChecklistItem.position)))


async def clear_analysis_state(db: AsyncSession, project_id: str) -> None:
    for model in (FindingRecord, QuestionRecord, ChecklistItem, Analysis):
        await db.execute(delete(model).where(model.project_id == project_id))


async def versions(db: AsyncSession, project_id: str) -> list[ProjectVersion]:
    return list(await db.scalars(select(ProjectVersion).where(ProjectVersion.project_id == project_id).order_by(ProjectVersion.number)))


async def version(db: AsyncSession, project_id: str, number: int) -> ProjectVersion | None:
    return await db.scalar(select(ProjectVersion).where(ProjectVersion.project_id == project_id, ProjectVersion.number == number))


async def latest_version_number(db: AsyncSession, project_id: str) -> int:
    return int(await db.scalar(select(func.max(ProjectVersion.number)).where(ProjectVersion.project_id == project_id)) or 0)


async def members(db: AsyncSession, project_id: str) -> list[tuple[ProjectMember, User]]:
    rows = await db.execute(select(ProjectMember, User).join(User, User.id == ProjectMember.user_id)
                            .where(ProjectMember.project_id == project_id).order_by(ProjectMember.created_at))
    return [(m, u) for m, u in rows.all()]


async def share_links(db: AsyncSession, project_id: str) -> list[ShareLink]:
    return list(await db.scalars(select(ShareLink).where(ShareLink.project_id == project_id).order_by(ShareLink.created_at.desc())))


async def share_link_by_hash(db: AsyncSession, token_hash: str) -> ShareLink | None:
    return await db.scalar(select(ShareLink).where(ShareLink.token_hash == token_hash))


async def webhooks(db: AsyncSession, project_id: str) -> list[Webhook]:
    return list(await db.scalars(select(Webhook).where(Webhook.project_id == project_id).order_by(Webhook.created_at)))


async def deliveries(db: AsyncSession, webhook_id: str, limit: int = 50) -> list[WebhookDelivery]:
    return list(await db.scalars(select(WebhookDelivery).where(WebhookDelivery.webhook_id == webhook_id)
                                 .order_by(WebhookDelivery.created_at.desc()).limit(limit)))
