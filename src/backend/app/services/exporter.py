import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ChangeItem, Patch, utc_now_iso
from app.services.queries import compute_patch_counts, to_change_public_out, to_patch_detail_out


@dataclass
class ExportStats:
    exported_patches: int
    exported_changes: int
    skipped_patches: int
    skipped_hidden_changes: int
    masked_private_notes: int
    public_notes: int


def build_public_snapshot(db: Session) -> tuple[dict, ExportStats]:
    """
    构建严格脱敏的公开只读快照：
    - 仅包含 status == 'published' 的公告（排除草稿与归档）
    - 仅包含 is_visible == 1 的改动条目（排除隐藏噪音）
    - 复用 to_change_public_out，确保 is_note_public == 0 的私密批注全部置为 None
    - 不包含 parse_jobs、.env 或任何管理员字段
    """
    total_patches = int(db.scalar(select(func.count(Patch.id))) or 0)
    patches = (
        db.scalars(
            select(Patch)
            .where(Patch.status == "published")
            .order_by(Patch.patch_date.desc(), Patch.created_at.desc())
        )
        .all()
    )
    published_ids = [p.id for p in patches]
    counts_map = compute_patch_counts(db, published_ids, visible_only=True, mode="all")

    rows = (
        db.execute(
            select(ChangeItem, Patch)
            .join(Patch, ChangeItem.patch_id == Patch.id)
            .where(Patch.status == "published")
            .order_by(Patch.patch_date.desc(), ChangeItem.sort_order.asc(), ChangeItem.created_at.asc())
        ).all()
        if published_ids
        else []
    )

    public_changes: list[dict] = []
    skipped_hidden = 0
    masked_private = 0
    public_notes = 0

    for item, patch in rows:
        has_note_text = bool(item.research_note and item.research_note.strip())
        if item.is_visible != 1:
            skipped_hidden += 1
            if has_note_text and not item.is_note_public:
                masked_private += 1
            continue
        if has_note_text:
            if item.is_note_public:
                public_notes += 1
            else:
                masked_private += 1
        out = to_change_public_out(item, patch).model_dump()
        # 双重保险：确认未携带 is_note_public 标记，且私密批注已被清空
        out.pop("is_note_public", None)
        if not item.is_note_public:
            out["research_note"] = None
            out["has_public_note"] = False
        public_changes.append(out)

    snapshot = {
        "schema_version": "0.1.0",
        "generated_at": utc_now_iso(),
        "patches": [to_patch_detail_out(p, counts_map[p.id]).model_dump() for p in patches],
        "changes": public_changes,
    }
    stats = ExportStats(
        exported_patches=len(patches),
        exported_changes=len(public_changes),
        skipped_patches=total_patches - len(patches),
        skipped_hidden_changes=skipped_hidden,
        masked_private_notes=masked_private,
        public_notes=public_notes,
    )
    return snapshot, stats


def export_public_snapshot(db: Session, output_path: Path) -> ExportStats:
    snapshot, stats = build_public_snapshot(db)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    return stats
