import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import get_db
from app.models import ChangeItem, ParseJob, Patch, utc_now_iso
from app.schemas import (
    ChangeItemAdminOut,
    ChangeItemCreate,
    ChangeItemUpdate,
    FetchUrlRequest,
    FetchUrlResponse,
    ParseJobOut,
    ParseRequest,
    ParseResponseOut,
    PatchCreate,
    PatchDetailOut,
    PatchListOut,
    PatchUpdate,
)
from app.services.fetcher import FetchError, fetch_official_announcement
from app.services.parser import ParserConfigError, parse_patch_with_llm
from app.services.queries import (
    build_live_audit_for_patch,
    compute_patch_counts,
    to_change_admin_out,
    to_parse_job_out,
    to_patch_detail_out,
    to_patch_list_out,
)

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.post("/verify")
def verify_admin_token() -> dict[str, bool]:
    return {"ok": True}


@router.post("/fetch-url", response_model=FetchUrlResponse)
def admin_fetch_url(payload: FetchUrlRequest) -> FetchUrlResponse:
    """从官方白名单公告页抓取完整正文（当前支持 Steam 官方中文新闻页）。"""
    try:
        res = fetch_official_announcement(payload.url)
    except FetchError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return FetchUrlResponse(
        title=res.title,
        patch_date=res.patch_date,
        raw_content=res.raw_content,
        source_url=res.source_url,
        image_count=res.image_count,
        line_count=res.line_count,
        char_count=res.char_count,
        provider=res.provider,
        warnings=res.warnings,
    )


# ---------- Patches CRUD ----------

@router.get("/patches", response_model=list[PatchListOut])
def admin_list_patches(db: Session = Depends(get_db)) -> list[PatchListOut]:
    patches = db.scalars(select(Patch).order_by(Patch.patch_date.desc(), Patch.created_at.desc())).all()
    counts_map = compute_patch_counts(db, [p.id for p in patches], visible_only=False)
    return [to_patch_list_out(p, counts_map[p.id]) for p in patches]


@router.get("/patches/{patch_id}", response_model=PatchDetailOut)
def admin_get_patch(patch_id: str, db: Session = Depends(get_db)) -> PatchDetailOut:
    patch = db.get(Patch, patch_id)
    if not patch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公告不存在")
    counts_map = compute_patch_counts(db, [patch.id], visible_only=False)
    return to_patch_detail_out(patch, counts_map[patch.id])


@router.post("/patches", response_model=PatchDetailOut, status_code=status.HTTP_201_CREATED)
def admin_create_patch(payload: PatchCreate, db: Session = Depends(get_db)) -> PatchDetailOut:
    now = utc_now_iso()
    patch = Patch(
        **payload.model_dump(),
        created_at=now,
        updated_at=now,
    )
    db.add(patch)
    db.commit()
    db.refresh(patch)
    counts_map = compute_patch_counts(db, [patch.id], visible_only=False)
    return to_patch_detail_out(patch, counts_map[patch.id])


@router.put("/patches/{patch_id}", response_model=PatchDetailOut)
def admin_update_patch(patch_id: str, payload: PatchUpdate, db: Session = Depends(get_db)) -> PatchDetailOut:
    patch = db.get(Patch, patch_id)
    if not patch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公告不存在")
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(patch, field, value)
    patch.updated_at = utc_now_iso()
    db.commit()
    db.refresh(patch)
    counts_map = compute_patch_counts(db, [patch.id], visible_only=False)
    return to_patch_detail_out(patch, counts_map[patch.id])


@router.delete("/patches/{patch_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_patch(patch_id: str, db: Session = Depends(get_db)) -> None:
    patch = db.get(Patch, patch_id)
    if not patch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公告不存在")
    db.delete(patch)
    db.commit()


# ---------- LLM Parse ----------

@router.post("/patches/{patch_id}/parse", response_model=ParseResponseOut)
def admin_parse_patch(
    patch_id: str,
    payload: ParseRequest | None = None,
    db: Session = Depends(get_db),
) -> ParseResponseOut:
    patch = db.get(Patch, patch_id)
    if not patch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公告不存在")
    req = payload or ParseRequest()
    try:
        job, items, audit = parse_patch_with_llm(
            db,
            patch,
            replace_unverified=req.replace_unverified,
            replace_all=req.replace_all,
            block_ids=req.block_ids,
            enable_retry=req.enable_retry,
        )
    except ParserConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI 解析失败：{exc}",
        ) from exc

    return ParseResponseOut(
        job=to_parse_job_out(job),
        summary=patch.summary,
        items=[to_change_admin_out(it) for it in items],
        audit=audit,
    )


@router.get("/patches/{patch_id}/audit")
def admin_get_patch_audit(patch_id: str, db: Session = Depends(get_db)) -> dict:
    patch = db.get(Patch, patch_id)
    if not patch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="公告不存在")
    return build_live_audit_for_patch(db, patch)


@router.get("/patches/{patch_id}/jobs", response_model=list[ParseJobOut])
def admin_list_parse_jobs(patch_id: str, db: Session = Depends(get_db)) -> list[ParseJobOut]:
    jobs = db.scalars(
        select(ParseJob).where(ParseJob.patch_id == patch_id).order_by(ParseJob.created_at.desc()).limit(20)
    ).all()
    return [to_parse_job_out(j) for j in jobs]


# ---------- ChangeItems CRUD ----------

@router.get("/changes", response_model=list[ChangeItemAdminOut])
def admin_list_changes(
    patch_id: str = Query(..., description="按公告 ID 查看全部草稿与已核对条目"),
    db: Session = Depends(get_db),
) -> list[ChangeItemAdminOut]:
    items = db.scalars(
        select(ChangeItem)
        .where(ChangeItem.patch_id == patch_id)
        .order_by(ChangeItem.sort_order.asc(), ChangeItem.created_at.asc())
    ).all()
    return [to_change_admin_out(it) for it in items]


@router.post("/changes", response_model=ChangeItemAdminOut, status_code=status.HTTP_201_CREATED)
def admin_create_change(payload: ChangeItemCreate, db: Session = Depends(get_db)) -> ChangeItemAdminOut:
    if not db.get(Patch, payload.patch_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="所属公告不存在")

    data = payload.model_dump(
        exclude={"modes", "related_names", "source_block_ids", "is_note_public", "is_verified", "is_visible"}
    )
    if (
        data["value_type"] == "exact"
        and data["value_before_num"] is not None
        and data["value_after_num"] is not None
        and data["delta_num"] is None
    ):
        data["delta_num"] = round(data["value_after_num"] - data["value_before_num"], 4)

    now = utc_now_iso()
    item = ChangeItem(
        **data,
        modes_json=json.dumps(payload.modes, ensure_ascii=False),
        related_names_json=json.dumps(payload.related_names, ensure_ascii=False),
        source_block_ids_json=json.dumps(payload.source_block_ids, ensure_ascii=False),
        is_note_public=1 if payload.is_note_public else 0,
        is_verified=1 if payload.is_verified else 0,
        is_visible=1 if payload.is_visible else 0,
        created_at=now,
        updated_at=now,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return to_change_admin_out(item)


@router.put("/changes/{change_id}", response_model=ChangeItemAdminOut)
def admin_update_change(
    change_id: str, payload: ChangeItemUpdate, db: Session = Depends(get_db)
) -> ChangeItemAdminOut:
    item = db.get(ChangeItem, change_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="改动条目不存在")

    data = payload.model_dump(exclude_unset=True)
    if "modes" in data and data["modes"] is not None:
        item.modes_json = json.dumps(data.pop("modes"), ensure_ascii=False)
    if "related_names" in data and data["related_names"] is not None:
        item.related_names_json = json.dumps(data.pop("related_names"), ensure_ascii=False)
    if "source_block_ids" in data and data["source_block_ids"] is not None:
        item.source_block_ids_json = json.dumps(data.pop("source_block_ids"), ensure_ascii=False)
    for bool_field in ("is_note_public", "is_verified", "is_visible"):
        if bool_field in data and data[bool_field] is not None:
            setattr(item, bool_field, 1 if data.pop(bool_field) else 0)
    for field, value in data.items():
        setattr(item, field, value)

    if (
        item.value_type == "exact"
        and item.value_before_num is not None
        and item.value_after_num is not None
        and "delta_num" not in payload.model_fields_set
    ):
        item.delta_num = round(item.value_after_num - item.value_before_num, 4)

    item.updated_at = utc_now_iso()
    db.commit()
    db.refresh(item)
    return to_change_admin_out(item)


@router.delete("/changes/{change_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_change(change_id: str, db: Session = Depends(get_db)) -> None:
    item = db.get(ChangeItem, change_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="改动条目不存在")
    db.delete(item)
    db.commit()
