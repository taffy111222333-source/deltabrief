from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_uuid() -> str:
    return str(uuid4())


class Patch(Base):
    """官方公告 / 版本主表。"""

    __tablename__ = "patches"
    __table_args__ = (Index("idx_patches_date_status", "patch_date", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    game_code: Mapped[str] = mapped_column(String(16), nullable=False, default="df")
    server: Mapped[str] = mapped_column(String(16), nullable=False, default="cn")
    season_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    season_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    patch_type: Mapped[str] = mapped_column(String(32), nullable=False)
    release_stage: Mapped[str] = mapped_column(String(16), nullable=False, default="current")  # upcoming / current / archive
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    patch_date: Mapped[str] = mapped_column(String(10), nullable=False)  # YYYY-MM-DD
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso, onupdate=utc_now_iso)

    change_items: Mapped[list["ChangeItem"]] = relationship(
        back_populates="patch",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ChangeItem.sort_order",
    )
    parse_jobs: Mapped[list["ParseJob"]] = relationship(
        back_populates="patch",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ParseJob.created_at.desc()",
    )


class ChangeItem(Base):
    """原子改动条目表（1 条 = 1 个对象 × 1 个属性/机制 × 1 种模式范围）。"""

    __tablename__ = "change_items"
    __table_args__ = (
        Index("idx_changes_patch", "patch_id"),
        Index("idx_changes_filter", "target_type", "direction", "is_visible"),
        Index("idx_changes_target", "target_name", "parent_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    patch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patches.id", ondelete="CASCADE"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # 1. 分类与模式
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    modes_json: Mapped[str] = mapped_column(Text, nullable=False, default='["hazard"]')
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)

    # 2. 改动对象（v0.2 通过 entity_id 关联标准实体表）
    parent_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    target_name: Mapped[str] = mapped_column(String(128), nullable=False)
    related_names_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    # 3. 属性与数值
    attribute_raw: Mapped[str] = mapped_column(String(128), nullable=False)
    attribute_std: Mapped[str | None] = mapped_column(String(64), nullable=True)
    value_type: Mapped[str] = mapped_column(String(32), nullable=False)
    value_before: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_after: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    value_before_num: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_after_num: Mapped[float | None] = mapped_column(Float, nullable=True)
    delta_num: Mapped[float | None] = mapped_column(Float, nullable=True)

    # 4. 语义判定与证据
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    impact_level: Mapped[str] = mapped_column(String(16), nullable=False, default="mid")
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    dev_intent: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    source_block_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    research_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_note_public: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # 5. 审核状态
    is_verified: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_visible: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso, onupdate=utc_now_iso)

    patch: Mapped["Patch"] = relationship(back_populates="change_items")


class ParseJob(Base):
    """AI 解析留痕表：记录模型原始输出、耗时与 Token，便于后续评测解析准确率。"""

    __tablename__ = "parse_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    patch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patches.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # running / success / failed
    raw_llm_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    audit_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=utc_now_iso)

    patch: Mapped["Patch"] = relationship(back_populates="parse_jobs")
