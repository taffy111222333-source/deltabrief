from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ChangeItem, Patch
from app.schemas import (
    CategoryType,
    DirectionType,
    ModeType,
    PaginatedChangesOut,
    PatchDetailOut,
    PatchListOut,
    ReleaseStage,
    TargetType,
)
from app.services.queries import (
    apply_mode_filter,
    apply_search_filter,
    compute_patch_counts,
    to_change_public_out,
    to_patch_detail_out,
    to_patch_list_out,
)

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "deltabrief", "version": "0.1.0"}


@router.get("/patches", response_model=list[PatchListOut])
def list_public_patches(
    mode: ModeType = Query(default="all", description="按模式统计每个版本的变动计数"),
    release_stage: ReleaseStage | None = Query(default=None, description="按版本阶段筛选：upcoming / current / archive"),
    include_archive: bool = Query(default=True, description="是否包含更早的历史归档版本"),
    db: Session = Depends(get_db),
) -> list[PatchListOut]:
    stmt = select(Patch).where(Patch.status == "published")
    if release_stage:
        stmt = stmt.where(Patch.release_stage == release_stage)
    elif not include_archive:
        stmt = stmt.where(Patch.release_stage.in_(["upcoming", "current"]))
    patches = db.scalars(stmt.order_by(Patch.patch_date.desc(), Patch.created_at.desc())).all()
    counts_map = compute_patch_counts(db, [p.id for p in patches], visible_only=True, mode=mode)
    return [to_patch_list_out(p, counts_map[p.id]) for p in patches]


@router.get("/patches/{patch_id}", response_model=PatchDetailOut)
def get_public_patch(patch_id: str, db: Session = Depends(get_db)) -> PatchDetailOut:
    patch = db.scalar(select(Patch).where(Patch.id == patch_id, Patch.status == "published"))
    if not patch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公告不存在或未发布")
    counts_map = compute_patch_counts(db, [patch.id], visible_only=True)
    return to_patch_detail_out(patch, counts_map[patch.id])


@router.get("/changes", response_model=PaginatedChangesOut)
def list_public_changes(
    mode: ModeType = Query(default="hazard", description="默认筛选烽火地带（含全模式）"),
    patch_id: str | None = Query(default=None),
    release_stage: ReleaseStage | None = Query(default=None),
    category: CategoryType | None = Query(default=None, description="按内容性质筛选：content(新增实装) / balance / mechanism / bugfix"),
    target_type: TargetType | None = Query(default=None),
    direction: DirectionType | None = Query(default=None),
    q: str | None = Query(default=None, description="跨字段关键词搜索"),
    has_note: bool = Query(default=False, description="仅看包含公开行研批注的条目"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedChangesOut:
    base = (
        select(ChangeItem, Patch)
        .join(Patch, ChangeItem.patch_id == Patch.id)
        .where(Patch.status == "published", ChangeItem.is_visible == 1)
    )
    base = apply_mode_filter(base, mode)

    if patch_id:
        base = base.where(ChangeItem.patch_id == patch_id)
    if release_stage:
        base = base.where(Patch.release_stage == release_stage)
    if category:
        base = base.where(ChangeItem.category == category)
    if target_type:
        base = base.where(ChangeItem.target_type == target_type)
    if direction:
        base = base.where(ChangeItem.direction == direction)
    if q and q.strip():
        base = apply_search_filter(base, q)
    if has_note:
        # 仅匹配已公开且非空的批注，避免通过筛选器探测私密批注是否存在
        base = base.where(
            ChangeItem.is_note_public == 1,
            ChangeItem.research_note.isnot(None),
            func.trim(ChangeItem.research_note) != "",
        )

    total = int(db.scalar(select(func.count()).select_from(base.subquery())) or 0)
    rows = db.execute(
        base.order_by(Patch.patch_date.desc(), ChangeItem.sort_order.asc(), ChangeItem.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedChangesOut(
        items=[to_change_public_out(item, patch) for item, patch in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
