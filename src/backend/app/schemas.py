import json
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ModeType = Literal["hazard", "warfare", "black_tide", "all"]
TargetType = Literal[
    "weapon",
    "attachment",
    "ammo",
    "armor",
    "collectible",
    "operator",
    "map",
    "system",
    "ai_npc",
    "other",
]
CategoryType = Literal["balance", "mechanism", "bugfix", "content", "event"]
ValueType = Literal["exact", "multi_stage", "qualitative", "mechanic"]
DirectionType = Literal["buff", "nerf", "adjust", "rework", "new", "fix"]
ImpactLevel = Literal["low", "mid", "high"]
PatchType = Literal["season", "mid_season", "balance_special", "hotfix", "other"]
ReleaseStage = Literal["upcoming", "current", "archive"]
PatchStatus = Literal["draft", "published", "archived"]
ServerType = Literal["cn", "global"]


def parse_json_str_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(x).strip() for x in data if str(x).strip()]
    except json.JSONDecodeError:
        pass
    return []


class DirectionCounts(BaseModel):
    buff: int = 0
    nerf: int = 0
    adjust: int = 0
    rework: int = 0
    new: int = 0
    fix: int = 0
    total: int = 0


# ---------- Patch Schemas ----------

class PatchBase(BaseModel):
    game_code: str = "df"
    server: ServerType = "cn"
    season_code: str | None = None
    season_name: str | None = None
    patch_type: PatchType = "mid_season"
    release_stage: ReleaseStage = "current"
    title: str = Field(..., min_length=1, max_length=256)
    patch_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    source_url: str | None = None
    raw_content: str = Field(..., min_length=1)
    summary: str | None = None

    @field_validator("source_url", "season_code", "season_name", "summary", mode="before")
    @classmethod
    def _empty_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v


class PatchCreate(PatchBase):
    status: PatchStatus = "draft"


class PatchUpdate(BaseModel):
    server: ServerType | None = None
    season_code: str | None = None
    season_name: str | None = None
    patch_type: PatchType | None = None
    release_stage: ReleaseStage | None = None
    title: str | None = Field(default=None, min_length=1, max_length=256)
    patch_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    source_url: str | None = None
    raw_content: str | None = Field(default=None, min_length=1)
    summary: str | None = None
    status: PatchStatus | None = None

    @field_validator("source_url", "season_code", "season_name", "summary", mode="before")
    @classmethod
    def _empty_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v


class PatchListOut(BaseModel):
    id: str
    game_code: str
    server: ServerType
    season_code: str | None
    season_name: str | None
    patch_type: PatchType
    release_stage: ReleaseStage
    title: str
    patch_date: str
    source_url: str | None
    summary: str | None
    status: PatchStatus
    counts: DirectionCounts
    created_at: str
    updated_at: str


class PatchDetailOut(PatchListOut):
    raw_content: str


class PatchBrief(BaseModel):
    id: str
    title: str
    patch_date: str
    season_code: str | None
    season_name: str | None
    patch_type: PatchType
    release_stage: ReleaseStage
    source_url: str | None


# ---------- ChangeItem Schemas ----------

class ChangeItemBase(BaseModel):
    sort_order: int = 0
    category: CategoryType = "balance"
    modes: list[ModeType] = Field(default_factory=lambda: ["hazard"], min_length=1)
    target_type: TargetType = "weapon"
    parent_name: str | None = None
    target_name: str = Field(..., min_length=1, max_length=128)
    related_names: list[str] = Field(default_factory=list)
    attribute_raw: str = Field(..., min_length=1, max_length=128)
    attribute_std: str | None = None
    value_type: ValueType = "exact"
    value_before: str | None = None
    value_after: str | None = None
    unit: str | None = None
    value_before_num: float | None = None
    value_after_num: float | None = None
    delta_num: float | None = None
    direction: DirectionType = "adjust"
    impact_level: ImpactLevel = "mid"
    change_summary: str = Field(..., min_length=1)
    dev_intent: str | None = None
    raw_snippet: str = Field(..., min_length=1)
    source_block_ids: list[str] = Field(default_factory=list)
    research_note: str | None = None
    is_note_public: bool = False
    is_verified: bool = False
    is_visible: bool = True

    @field_validator(
        "parent_name",
        "attribute_std",
        "value_before",
        "value_after",
        "unit",
        "dev_intent",
        "research_note",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("related_names", mode="before")
    @classmethod
    def _clean_related(cls, v):
        if v is None:
            return []
        if isinstance(v, list):
            seen: list[str] = []
            for item in v:
                s = str(item).strip()
                if s and s not in seen:
                    seen.append(s)
            return seen
        return v

    @field_validator("modes")
    @classmethod
    def _dedupe_modes(cls, v: list[ModeType]) -> list[ModeType]:
        if "all" in v:
            return ["all"]
        return list(dict.fromkeys(v))


class ChangeItemCreate(ChangeItemBase):
    patch_id: str


class ChangeItemUpdate(BaseModel):
    sort_order: int | None = None
    category: CategoryType | None = None
    modes: list[ModeType] | None = Field(default=None, min_length=1)
    target_type: TargetType | None = None
    parent_name: str | None = None
    target_name: str | None = Field(default=None, min_length=1, max_length=128)
    related_names: list[str] | None = None
    attribute_raw: str | None = Field(default=None, min_length=1, max_length=128)
    attribute_std: str | None = None
    value_type: ValueType | None = None
    value_before: str | None = None
    value_after: str | None = None
    unit: str | None = None
    value_before_num: float | None = None
    value_after_num: float | None = None
    delta_num: float | None = None
    direction: DirectionType | None = None
    impact_level: ImpactLevel | None = None
    change_summary: str | None = Field(default=None, min_length=1)
    dev_intent: str | None = None
    raw_snippet: str | None = Field(default=None, min_length=1)
    source_block_ids: list[str] | None = None
    research_note: str | None = None
    is_note_public: bool | None = None
    is_verified: bool | None = None
    is_visible: bool | None = None

    @field_validator(
        "parent_name",
        "attribute_std",
        "value_before",
        "value_after",
        "unit",
        "dev_intent",
        "research_note",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("modes")
    @classmethod
    def _dedupe_modes(cls, v: list[ModeType] | None) -> list[ModeType] | None:
        if v is None:
            return None
        if "all" in v:
            return ["all"]
        return list(dict.fromkeys(v))


class ChangeItemPublicOut(BaseModel):
    """前台只读输出：当 is_note_public=0 时，后端强制将 research_note 置为 None，且不暴露 is_note_public。"""

    id: str
    patch_id: str
    sort_order: int
    category: CategoryType
    modes: list[str]
    target_type: TargetType
    parent_name: str | None
    target_name: str
    related_names: list[str]
    attribute_raw: str
    attribute_std: str | None
    value_type: ValueType
    value_before: str | None
    value_after: str | None
    unit: str | None
    value_before_num: float | None
    value_after_num: float | None
    delta_num: float | None
    direction: DirectionType
    impact_level: ImpactLevel
    change_summary: str
    dev_intent: str | None
    raw_snippet: str
    research_note: str | None
    has_public_note: bool
    patch: PatchBrief
    created_at: str
    updated_at: str


class ChangeItemAdminOut(BaseModel):
    id: str
    patch_id: str
    sort_order: int
    category: CategoryType
    modes: list[str]
    target_type: TargetType
    parent_name: str | None
    target_name: str
    related_names: list[str]
    attribute_raw: str
    attribute_std: str | None
    value_type: ValueType
    value_before: str | None
    value_after: str | None
    unit: str | None
    value_before_num: float | None
    value_after_num: float | None
    delta_num: float | None
    direction: DirectionType
    impact_level: ImpactLevel
    change_summary: str
    dev_intent: str | None
    raw_snippet: str
    source_block_ids: list[str]
    research_note: str | None
    is_note_public: bool
    is_verified: bool
    is_visible: bool
    created_at: str
    updated_at: str


class PaginatedChangesOut(BaseModel):
    items: list[ChangeItemPublicOut]
    total: int
    page: int
    page_size: int


# ---------- ParseJob / LLM Schemas ----------

class ParseRequest(BaseModel):
    replace_unverified: bool = True
    replace_all: bool = False
    block_ids: list[str] | None = None
    enable_retry: bool = True


class ParseJobOut(BaseModel):
    id: str
    patch_id: str
    model_name: str
    prompt_version: str
    status: str
    parsed_count: int
    prompt_tokens: int
    output_tokens: int
    latency_ms: int
    coverage_ratio: float | None = None
    missing_count: int = 0
    warning_count: int = 0
    error_message: str | None
    created_at: str


class ParseResponseOut(BaseModel):
    job: ParseJobOut
    summary: str | None
    items: list[ChangeItemAdminOut]
    audit: dict | None = None


class FetchUrlRequest(BaseModel):
    url: str = Field(..., min_length=1)


class FetchUrlResponse(BaseModel):
    title: str
    patch_date: str | None
    raw_content: str
    source_url: str
    image_count: int
    line_count: int
    char_count: int
    provider: str
    warnings: list[str] = Field(default_factory=list)


class LLMIgnoredBlock(BaseModel):
    block_id: str
    reason: str = "已忽略"


class LLMChangeItem(BaseModel):
    category: str = "balance"
    modes: list[str] = Field(default_factory=lambda: ["hazard"])
    target_type: str = "other"
    parent_name: str | None = None
    target_name: str
    related_names: list[str] = Field(default_factory=list)
    attribute_raw: str
    attribute_std: str | None = None
    value_type: str = "qualitative"
    value_before: str | None = None
    value_after: str | None = None
    unit: str | None = None
    value_before_num: float | None = None
    value_after_num: float | None = None
    delta_num: float | None = None
    direction: str = "adjust"
    impact_level: str = "mid"
    change_summary: str
    dev_intent: str | None = None
    raw_snippet: str
    source_block_ids: list[str] = Field(default_factory=list)


class LLMParsePayload(BaseModel):
    summary: str | None = None
    items: list[LLMChangeItem] = Field(default_factory=list)
    ignored_blocks: list[LLMIgnoredBlock] = Field(default_factory=list)
