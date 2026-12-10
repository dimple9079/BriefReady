"""Version tracking: immutable project snapshots and comparisons."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, Unprocessable
from app.models import Project, ProjectVersion, User
from app.repositories import workspace as repo
from app.schemas.workspace import FindingChange, VersionCompare, VersionDetail, VersionOut
from app.services import project_service as ps

TRACKED = ("status", "review_state", "title", "statement", "severity", "polarity", "resolution")


async def build_snapshot(db: AsyncSession, p: Project) -> dict[str, Any]:
    state = await ps.current_state(db, p)
    messages = await ps.load_messages(db, p.id)
    checklist = ps.checklist_out(await repo.checklist(db, p.id))
    return {
        "project": {"id": p.id, "name": p.name, "project_type": p.project_type, "language": p.language, "tone": p.tone},
        "analysis_id": p.current_analysis_id,
        "analysis_mode": state.analysis_mode.value if state else None,
        "messages": [m.model_dump(mode="json") for m in messages],
        "evidence": [e.model_dump(mode="json") for e in state.evidence] if state else [],
        "findings": [f.model_dump(mode="json") for f in state.findings] if state else [],
        "questions": [q.model_dump(mode="json") for q in state.questions] if state else [],
        "checklist": [c.model_dump(mode="json") for c in checklist],
        "coverage": state.coverage.model_dump(mode="json") if state else None,
    }


def version_out(v: ProjectVersion) -> VersionOut:
    return VersionOut(id=v.id, number=v.number, label=v.label, created_by=v.created_by, created_at=v.created_at,
                      resolution_percent=v.resolution_percent, finding_count=len(v.snapshot.get("findings", [])))


async def create_version(db: AsyncSession, user: User, p: Project, label: str | None) -> ProjectVersion:
    snap = await build_snapshot(db, p)
    number = await repo.latest_version_number(db, p.id) + 1
    cov = snap.get("coverage") or {}
    v = ProjectVersion(project_id=p.id, number=number, label=(label or f"Version {number}").strip(), created_by=user.id,
                       resolution_percent=float(cov.get("resolution_percent", 0.0)), snapshot=snap)
    db.add(v)
    await db.flush()
    return v


async def get_version(db: AsyncSession, p: Project, number: int) -> ProjectVersion:
    v = await repo.version(db, p.id, number)
    if v is None:
        raise NotFound(f"Version {number} not found.")
    return v


def version_detail(v: ProjectVersion) -> VersionDetail:
    return VersionDetail(**version_out(v).model_dump(), snapshot=v.snapshot)


def _identity(f: dict[str, Any]) -> str:
    """Stable identity across re-analyses (finding IDs are renumbered each run)."""
    orig = f.get("original") or {}
    title = (orig.get("title") or f.get("title") or "").lower().strip()
    if f.get("type") == "missing_decision":
        return f"missing|{f.get('slot')}"
    if f.get("type") == "conflict":
        return f"conflict|{f.get('slot')}"
    return f"{orig.get('type') or f.get('type')}|{title}|{f.get('polarity')}"


def compare(a: ProjectVersion, b: ProjectVersion) -> VersionCompare:
    fa = {_identity(f): f for f in a.snapshot.get("findings", [])}
    fb = {_identity(f): f for f in b.snapshot.get("findings", [])}
    added = [FindingChange(key=k, title=f["title"], type=f["type"], to_finding_id=f["id"]) for k, f in fb.items() if k not in fa]
    removed = [FindingChange(key=k, title=f["title"], type=f["type"], from_finding_id=f["id"]) for k, f in fa.items() if k not in fb]
    changed, unchanged = [], 0
    for k in fa.keys() & fb.keys():
        x, y = fa[k], fb[k]
        diff = {field: [x.get(field), y.get(field)] for field in TRACKED if x.get(field) != y.get(field)}
        if diff:
            changed.append(FindingChange(key=k, title=y["title"], type=y["type"], from_finding_id=x["id"], to_finding_id=y["id"], changes=diff))
        else:
            unchanged += 1
    ma = {(m["id"], m["text"]) for m in a.snapshot.get("messages", [])}
    mb = {(m["id"], m["text"]) for m in b.snapshot.get("messages", [])}
    ca = float((a.snapshot.get("coverage") or {}).get("resolution_percent", 0.0))
    cb = float((b.snapshot.get("coverage") or {}).get("resolution_percent", 0.0))
    changed.sort(key=lambda c: c.key)
    return VersionCompare(from_version=a.number, to_version=b.number, added=added, removed=removed, changed=changed, unchanged=unchanged,
                          messages_added=len(mb - ma), messages_removed=len(ma - mb), coverage_from=ca, coverage_to=cb,
                          coverage_delta=round(cb - ca, 1))


async def compare_versions(db: AsyncSession, p: Project, from_n: int, to_n: int) -> VersionCompare:
    if from_n == to_n:
        raise Unprocessable("Choose two different versions to compare.", code="same_version")
    return compare(await get_version(db, p, from_n), await get_version(db, p, to_n))
