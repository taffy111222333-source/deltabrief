import json

from sqlalchemy import Select, case, func, or_, select
from sqlalchemy.orm import Session

from app.models import ChangeItem, ParseJob, Patch
from app.services.auditor import audit_parse_result
from app.schemas import (
    ChangeItemAdminOut,
    ChangeItemPublicOut,
    DirectionCounts,
    ParseJobOut,
    PatchBrief,
    PatchDetailOut,
    PatchListOut,
    parse_json_str_list,
)


def compute_patch_counts(
    db: Session, patch_ids: list[str], *, visible_only: bool = True, mode: str | None = None
) -> dict[str, DirectionCounts]:
    if not patch_ids:
        return {}

    stmt = select(
        ChangeItem.patch_id,
        func.sum(case((ChangeItem.direction == "buff", 1), else_=0)).label("buff"),
        func.sum(case((ChangeItem.direction == "nerf", 1), else_=0)).label("nerf"),
        func.sum(case((ChangeItem.direction == "adjust", 1), else_=0)).label("adjust"),
        func.sum(case((ChangeItem.direction == "rework", 1), else_=0)).label("rework"),
        func.sum(case((ChangeItem.direction == "new", 1), else_=0)).label("new"),
        func.sum(case((ChangeItem.direction == "fix", 1), else_=0)).label("fix"),
        func.count(ChangeItem.id).label("total"),
    ).where(ChangeItem.patch_id.in_(patch_ids))

    if visible_only:
        stmt = stmt.where(ChangeItem.is_visible == 1)
    if mode and mode != "all":
        stmt = apply_mode_filter(stmt, mode)

    stmt = stmt.group_by(ChangeItem.patch_id)
    result: dict[str, DirectionCounts] = {pid: DirectionCounts() for pid in patch_ids}
    for row in db.execute(stmt).all():
        result[row.patch_id] = DirectionCounts(
            buff=int(row.buff or 0),
            nerf=int(row.nerf or 0),
            adjust=int(row.adjust or 0),
            rework=int(row.rework or 0),
            new=int(row.new or 0),
            fix=int(row.fix or 0),
            total=int(row.total or 0),
        )
    return result


def apply_mode_filter(stmt: Select, mode: str) -> Select:
    """
    模式隔离：当筛选 hazard/warfare/black_tide 时，
    同时包含该模式本身与 all（全模式），排除其他单一模式。
    """
    if mode == "all":
        return stmt
    return stmt.where(
        or_(
            ChangeItem.modes_json.contains(f'"{mode}"'),
            ChangeItem.modes_json.contains('"all"'),
        )
    )


def apply_search_filter(stmt: Select, q: str) -> Select:
    """跨字段关键词搜索，确保搜关联干员（如露娜）或父级枪械（如 K437）都能命中。"""
    pattern = f"%{q.strip()}%"
    return stmt.where(
        or_(
            ChangeItem.target_name.ilike(pattern),
            ChangeItem.parent_name.ilike(pattern),
            ChangeItem.related_names_json.ilike(pattern),
            ChangeItem.attribute_raw.ilike(pattern),
            ChangeItem.attribute_std.ilike(pattern),
            ChangeItem.change_summary.ilike(pattern),
            ChangeItem.raw_snippet.ilike(pattern),
        )
    )


def to_patch_list_out(patch: Patch, counts: DirectionCounts) -> PatchListOut:
    return PatchListOut(
        id=patch.id,
        game_code=patch.game_code,
        server=patch.server,  # type: ignore[arg-type]
        season_code=patch.season_code,
        season_name=patch.season_name,
        patch_type=patch.patch_type,  # type: ignore[arg-type]
        release_stage=patch.release_stage,  # type: ignore[arg-type]
        title=patch.title,
        patch_date=patch.patch_date,
        source_url=patch.source_url,
        summary=patch.summary,
        status=patch.status,  # type: ignore[arg-type]
        counts=counts,
        created_at=patch.created_at,
        updated_at=patch.updated_at,
    )


def to_patch_detail_out(patch: Patch, counts: DirectionCounts) -> PatchDetailOut:
    return PatchDetailOut(**to_patch_list_out(patch, counts).model_dump(), raw_content=patch.raw_content)


def to_change_public_out(item: ChangeItem, patch: Patch) -> ChangeItemPublicOut:
    is_public = bool(item.is_note_public) and bool(item.research_note and item.research_note.strip())
    return ChangeItemPublicOut(
        id=item.id,
        patch_id=item.patch_id,
        sort_order=item.sort_order,
        category=item.category,  # type: ignore[arg-type]
        modes=parse_json_str_list(item.modes_json),
        target_type=item.target_type,  # type: ignore[arg-type]
        parent_name=item.parent_name,
        target_name=item.target_name,
        related_names=parse_json_str_list(item.related_names_json),
        attribute_raw=item.attribute_raw,
        attribute_std=item.attribute_std,
        value_type=item.value_type,  # type: ignore[arg-type]
        value_before=item.value_before,
        value_after=item.value_after,
        unit=item.unit,
        value_before_num=item.value_before_num,
        value_after_num=item.value_after_num,
        delta_num=item.delta_num,
        direction=item.direction,  # type: ignore[arg-type]
        impact_level=item.impact_level,  # type: ignore[arg-type]
        change_summary=item.change_summary,
        dev_intent=item.dev_intent,
        raw_snippet=item.raw_snippet,
        # 严格在后端脱敏：私密批注绝不发给浏览器
        research_note=item.research_note if is_public else None,
        has_public_note=is_public,
        patch=PatchBrief(
            id=patch.id,
            title=patch.title,
            patch_date=patch.patch_date,
            season_code=patch.season_code,
            season_name=patch.season_name,
            patch_type=patch.patch_type,  # type: ignore[arg-type]
            release_stage=patch.release_stage,  # type: ignore[arg-type]
            source_url=patch.source_url,
        ),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def to_change_admin_out(item: ChangeItem) -> ChangeItemAdminOut:
    return ChangeItemAdminOut(
        id=item.id,
        patch_id=item.patch_id,
        sort_order=item.sort_order,
        category=item.category,  # type: ignore[arg-type]
        modes=parse_json_str_list(item.modes_json),
        target_type=item.target_type,  # type: ignore[arg-type]
        parent_name=item.parent_name,
        target_name=item.target_name,
        related_names=parse_json_str_list(item.related_names_json),
        attribute_raw=item.attribute_raw,
        attribute_std=item.attribute_std,
        value_type=item.value_type,  # type: ignore[arg-type]
        value_before=item.value_before,
        value_after=item.value_after,
        unit=item.unit,
        value_before_num=item.value_before_num,
        value_after_num=item.value_after_num,
        delta_num=item.delta_num,
        direction=item.direction,  # type: ignore[arg-type]
        impact_level=item.impact_level,  # type: ignore[arg-type]
        change_summary=item.change_summary,
        dev_intent=item.dev_intent,
        raw_snippet=item.raw_snippet,
        source_block_ids=parse_json_str_list(item.source_block_ids_json),
        research_note=item.research_note,
        is_note_public=bool(item.is_note_public),
        is_verified=bool(item.is_verified),
        is_visible=bool(item.is_visible),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def to_parse_job_out(job: ParseJob) -> ParseJobOut:
    coverage_ratio: float | None = None
    missing_count = 0
    warning_count = 0
    if job.audit_json:
        try:
            audit = json.loads(job.audit_json)
            coverage_ratio = audit.get("coverage_ratio")
            missing_count = int(audit.get("missing_count", 0) or 0)
            warning_count = int(audit.get("warning_count", 0) or 0)
        except json.JSONDecodeError:
            pass
    return ParseJobOut(
        id=job.id,
        patch_id=job.patch_id,
        model_name=job.model_name,
        prompt_version=job.prompt_version,
        status=job.status,
        parsed_count=job.parsed_count,
        prompt_tokens=job.prompt_tokens,
        output_tokens=job.output_tokens,
        latency_ms=job.latency_ms,
        coverage_ratio=coverage_ratio,
        missing_count=missing_count,
        warning_count=warning_count,
        error_message=job.error_message,
        created_at=job.created_at,
    )


def get_latest_ignored_blocks(db: Session, patch_id: str) -> list[dict]:
    latest = db.scalar(
        select(ParseJob)
        .where(ParseJob.patch_id == patch_id, ParseJob.audit_json.isnot(None))
        .order_by(ParseJob.created_at.desc())
        .limit(1)
    )
    if not latest or not latest.audit_json:
        return []
    try:
        data = json.loads(latest.audit_json)
        ignored = data.get("ignored_blocks")
        if isinstance(ignored, list):
            return ignored
    except json.JSONDecodeError:
        pass
    return []


def build_live_audit_for_patch(db: Session, patch: Patch) -> dict:
    """结合当前数据库中的 change_items 与最近一次解析的 ignored_blocks 实时计算覆盖率。"""
    items = db.scalars(
        select(ChangeItem)
        .where(ChangeItem.patch_id == patch.id)
        .order_by(ChangeItem.sort_order.asc())
    ).all()
    item_dicts = [
        {
            "id": it.id,
            "target_name": it.target_name,
            "parent_name": it.parent_name,
            "attribute_raw": it.attribute_raw,
            "change_summary": it.change_summary,
            "value_before": it.value_before,
            "value_after": it.value_after,
            "raw_snippet": it.raw_snippet,
            "source_block_ids_json": it.source_block_ids_json,
        }
        for it in items
    ]
    ignored = get_latest_ignored_blocks(db, patch.id)
    return audit_parse_result(patch.raw_content, item_dicts, ignored)
