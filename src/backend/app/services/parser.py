import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from openai import OpenAI
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ChangeItem, ParseJob, Patch, utc_now_iso
from app.schemas import LLMChangeItem, LLMParsePayload

PROMPT_VERSION = "v1.0"
MAX_CHUNK_CHARS = 3500

VALID_MODES = {"hazard", "warfare", "black_tide", "all"}
VALID_TARGET_TYPES = {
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
}
VALID_CATEGORIES = {"balance", "mechanism", "bugfix", "content", "event"}
VALID_VALUE_TYPES = {"exact", "multi_stage", "qualitative", "mechanic"}
VALID_DIRECTIONS = {"buff", "nerf", "adjust", "rework", "new", "fix"}
VALID_IMPACTS = {"low", "mid", "high"}

# 轻量属性名标准化映射（v0.2 升级为数据库 glossary_terms 表）
ATTRIBUTE_SYNONYMS = {
    "操控速度": "操控速度",
    "操纵速度": "操控速度",
    "操速": "操控速度",
    "基础操控速度": "操控速度",
    "基础操速": "操控速度",
    "操控速度惩罚": "操控速度",
    "基础伤害": "基础伤害",
    "单发伤害": "基础伤害",
    "护甲伤害": "护甲伤害",
    "甲伤": "护甲伤害",
    "伤害衰减": "射程衰减",
    "射程衰减": "射程衰减",
    "多段射程衰减": "射程衰减",
    "多段射程衰减倍率": "射程衰减",
    "腰际射击精度": "腰射精度",
    "腰射精度": "腰射精度",
    "后坐力控制": "后坐力控制",
    "后坐力": "后坐力控制",
    "据枪稳定性": "据枪稳定性",
    "据枪": "据枪稳定性",
    "爆头倍率": "爆头倍率",
    "爆头伤害倍率": "爆头倍率",
    "弹匣容量": "弹匣容量",
    "扩容弹匣容量": "弹匣容量",
    "冷却时间": "冷却时间",
    "冷却": "冷却时间",
    "技能冷却": "冷却时间",
    "射速": "射速",
    "有效射程": "有效射程",
    "初速度": "子弹初速",
    "弹道初速度": "子弹初速",
}

SYSTEM_PROMPT = """你是《三角洲行动》版本更新公告的结构化解析引擎。请将输入的官方公告拆解为**严格 JSON**，不要输出任何额外说明或 Markdown 代码块。

输出格式：
{
  "summary": "1-2句总结本段/本版本核心平衡变化（中文）",
  "items": [
    {
      "category": "balance | mechanism | bugfix | content | event",
      "modes": ["hazard"] ,
      "target_type": "weapon | attachment | ammo | armor | collectible | operator | map | system | ai_npc | other",
      "parent_name": "从属父级名称（如配件所属枪械 K437突击步枪、技能所属干员 深蓝、撤离点所属地图 巴克什），无则为 null",
      "target_name": "改动主体名称（如 长矛手长枪管组合、KC17突击步枪、5.56×45mm CINDER 燃烧弹）",
      "related_names": ["跨实体联动对象，例如某弹药影响露娜透视时填 ['露娜']"],
      "attribute_raw": "原文属性或维度（如 操控速度惩罚）",
      "attribute_std": "标准化属性名（如 操控速度 / 基础伤害 / 护甲伤害 / 射程衰减 / 腰射精度 / 后坐力控制 / 据枪稳定性 / 爆头倍率 / 弹匣容量 / 冷却时间 / 机制）",
      "value_type": "exact | multi_stage | qualitative | mechanic",
      "value_before": "改动前展示文本，可为 null",
      "value_after": "改动后展示文本，可为 null",
      "unit": "单位（点/倍/发/米/秒/% 等），无则为 null",
      "value_before_num": -7,
      "value_after_num": -2,
      "delta_num": 5,
      "direction": "buff | nerf | adjust | rework | new | fix",
      "impact_level": "low | mid | high",
      "change_summary": "一句话清晰人话摘要",
      "dev_intent": "官方明确提到的设计意图/背景原因，无则为 null",
      "raw_snippet": "对应的原文摘录"
    }
  ]
}

关键规则（必须严格遵守）：
1. **原子拆分**：1 条 item = 1 个对象 × 1 个属性/机制 × 1 种模式范围。若一句话同时写了“新增内置冷却”和“修复某 Bug”，必须拆成 2 条。
2. **模式识别**：modes 只能取 hazard(烽火地带)、warfare(全面战场)、black_tide(黑潮爆破)、all(全模式)。“双模式”通常为 ["hazard", "warfare"]；若原文未明确写模式，默认 ["all"] 或结合上下文段落标题判断。
3. **禁止盲目按数字大小判加强/削弱**：
   - 操控速度惩罚由 -7 → -2 是 **buff**（惩罚变轻，delta_num = 5）。
   - 技能冷却由 30秒 → 25秒 是 **buff**（冷却变短）。
   - 负面减益/后坐力增大、伤害降低、新增冷却限制 是 **nerf**。
   - Bug 修复归为 **fix**（若修复后实战等效加强/削弱，可在 change_summary 括号注明）。
4. **数值字段**：只有 value_type == "exact" 时才填写 value_before_num / value_after_num / delta_num（纯数字），否则均为 null。
5. **必须收录新增实装玩法内容，同时过滤纯活动噪音**：
   - 新干员（含核心技能机制）、新武器、新配件、新弹药、新地图/地图焕新、新收集品、新玩法模式属于核心版本变化，必须收录并标记 `category="content"`、`direction="new"`（地图整体重做可标 `rework`）。
   - 福利活动、签到、皮肤上新、商城礼包、联动外观属于噪音，标记 `category="event"`（可略过纯促销文案）。
"""


@dataclass
class LLMCallResult:
    content: str
    prompt_tokens: int = 0
    output_tokens: int = 0


LLMCaller = Callable[[str, str], LLMCallResult]


class ParserConfigError(ValueError):
    """LLM API 未配置或配置无效。"""


def split_announcement(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[str]:
    """按标题或空行分段，防止超长赛季公告触发输出截断或漏条目。"""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned]

    # 按常见中文公告大标题/Markdown 标题/双换行切分
    blocks = re.split(r"\n(?=#{1,4}\s|【|[一二三四五六七八九十]+、|\n)", cleaned)
    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0

    for block in blocks:
        piece = block.strip()
        if not piece:
            continue
        if len(piece) > max_chars:
            if buf:
                chunks.append("\n\n".join(buf))
                buf, buf_len = [], 0
            for start in range(0, len(piece), max_chars):
                chunks.append(piece[start : start + max_chars])
            continue
        if buf_len + len(piece) + 2 > max_chars and buf:
            chunks.append("\n\n".join(buf))
            buf, buf_len = [], 0
        buf.append(piece)
        buf_len += len(piece) + 2

    if buf:
        chunks.append("\n\n".join(buf))
    return chunks or [cleaned]


def extract_json_text(raw: str) -> str:
    """去除可能包裹在外的 Markdown 代码块并定位最外层 JSON 对象。"""
    text = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        return fence_match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def normalize_attribute_std(attr_raw: str, attr_std: str | None) -> str | None:
    if attr_std and attr_std.strip():
        candidate = attr_std.strip()
        return ATTRIBUTE_SYNONYMS.get(candidate, candidate)
    raw = attr_raw.strip()
    if raw in ATTRIBUTE_SYNONYMS:
        return ATTRIBUTE_SYNONYMS[raw]
    for key, std in ATTRIBUTE_SYNONYMS.items():
        if key in raw:
            return std
    return None


def _normalize_item(item: LLMChangeItem, patch_id: str, sort_order: int) -> ChangeItem:
    category = item.category if item.category in VALID_CATEGORIES else "balance"
    modes = [m for m in item.modes if m in VALID_MODES]
    if not modes:
        modes = ["hazard"]
    if "all" in modes:
        modes = ["all"]
    else:
        modes = list(dict.fromkeys(modes))

    target_type = item.target_type if item.target_type in VALID_TARGET_TYPES else "other"
    value_type = item.value_type if item.value_type in VALID_VALUE_TYPES else "qualitative"
    direction = item.direction if item.direction in VALID_DIRECTIONS else "adjust"
    impact_level = item.impact_level if item.impact_level in VALID_IMPACTS else "mid"

    before_num = item.value_before_num if value_type == "exact" else None
    after_num = item.value_after_num if value_type == "exact" else None
    delta_num = item.delta_num if value_type == "exact" else None
    if value_type == "exact" and before_num is not None and after_num is not None and delta_num is None:
        delta_num = round(after_num - before_num, 4)

    related = list(dict.fromkeys(str(x).strip() for x in item.related_names if str(x).strip()))
    # 仅福利活动/外观噪音默认隐藏；新增实装玩法内容（content）默认展示
    is_visible = 0 if category == "event" else 1

    now = utc_now_iso()
    return ChangeItem(
        patch_id=patch_id,
        sort_order=sort_order,
        category=category,
        modes_json=json.dumps(modes, ensure_ascii=False),
        target_type=target_type,
        parent_name=item.parent_name.strip() if item.parent_name else None,
        target_name=item.target_name.strip(),
        related_names_json=json.dumps(related, ensure_ascii=False),
        attribute_raw=item.attribute_raw.strip(),
        attribute_std=normalize_attribute_std(item.attribute_raw, item.attribute_std),
        value_type=value_type,
        value_before=str(item.value_before).strip() if item.value_before is not None else None,
        value_after=str(item.value_after).strip() if item.value_after is not None else None,
        unit=item.unit.strip() if item.unit else None,
        value_before_num=before_num,
        value_after_num=after_num,
        delta_num=delta_num,
        direction=direction,
        impact_level=impact_level,
        change_summary=item.change_summary.strip(),
        dev_intent=item.dev_intent.strip() if item.dev_intent else None,
        raw_snippet=item.raw_snippet.strip(),
        research_note=None,
        is_note_public=0,
        is_verified=0,
        is_visible=is_visible,
        created_at=now,
        updated_at=now,
    )


def _default_llm_caller(system_prompt: str, user_prompt: str) -> LLMCallResult:
    api_key = settings.llm_api_key.strip()
    if not api_key or api_key.startswith("replace_with_your_"):
        raise ParserConfigError(
            "尚未在 src/backend/.env 中配置有效的 LLM_API_KEY，请填入 DeepSeek（或其他 OpenAI 兼容）Key 后重试，或先使用「手动新增条目」。"
        )

    client = OpenAI(
        api_key=api_key,
        base_url=settings.llm_base_url.strip(),
        timeout=settings.llm_timeout_seconds,
    )
    resp = client.chat.completions.create(
        model=settings.llm_model.strip(),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.1,
    )
    content = resp.choices[0].message.content or "{}"
    usage = resp.usage
    return LLMCallResult(
        content=content,
        prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
    )


def parse_patch_with_llm(
    db: Session,
    patch: Patch,
    *,
    replace_unverified: bool = True,
    replace_all: bool = False,
    caller: LLMCaller | None = None,
) -> tuple[ParseJob, list[ChangeItem]]:
    """
    调用 LLM 将 patch.raw_content 拆解为原子改动条目并留痕到 parse_jobs。
    支持通过 caller 注入 mock 函数以进行离线单元测试。
    """
    invoke = caller or _default_llm_caller
    job = ParseJob(
        patch_id=patch.id,
        model_name=settings.llm_model.strip(),
        prompt_version=PROMPT_VERSION,
        status="running",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    started = time.perf_counter()
    raw_outputs: list[str] = []
    summaries: list[str] = []
    parsed_items: list[LLMChangeItem] = []
    total_prompt_tokens = 0
    total_output_tokens = 0

    try:
        chunks = split_announcement(patch.raw_content)
        for idx, chunk in enumerate(chunks, start=1):
            header = f"公告标题：{patch.title}\n发布日期：{patch.patch_date}\n"
            if len(chunks) > 1:
                header += f"当前分片：第 {idx}/{len(chunks)} 段\n"
            user_prompt = f"{header}\n公告正文：\n{chunk}"

            res = invoke(SYSTEM_PROMPT, user_prompt)
            raw_outputs.append(res.content)
            total_prompt_tokens += res.prompt_tokens
            total_output_tokens += res.output_tokens

            json_str = extract_json_text(res.content)
            payload = LLMParsePayload.model_validate(json.loads(json_str))
            if payload.summary and payload.summary.strip():
                summaries.append(payload.summary.strip())
            parsed_items.extend(payload.items)

        # 清理旧草稿（默认保留已人工核对的条目）
        if replace_all:
            db.execute(delete(ChangeItem).where(ChangeItem.patch_id == patch.id))
        elif replace_unverified:
            db.execute(
                delete(ChangeItem).where(ChangeItem.patch_id == patch.id, ChangeItem.is_verified == 0)
            )

        existing_count = db.query(ChangeItem).filter(ChangeItem.patch_id == patch.id).count()
        new_rows: list[ChangeItem] = []
        for offset, llm_item in enumerate(parsed_items):
            row = _normalize_item(llm_item, patch.id, existing_count + offset + 1)
            db.add(row)
            new_rows.append(row)

        if not patch.summary and summaries:
            patch.summary = "；".join(summaries[:2])
            patch.updated_at = utc_now_iso()

        job.status = "success"
        job.raw_llm_output = json.dumps(raw_outputs, ensure_ascii=False)
        job.parsed_count = len(new_rows)
        job.prompt_tokens = total_prompt_tokens
        job.output_tokens = total_output_tokens
        job.latency_ms = int((time.perf_counter() - started) * 1000)
        db.commit()
    except Exception as exc:
        db.rollback()
        failed_job = db.get(ParseJob, job.id)
        if failed_job is not None:
            failed_job.status = "failed"
            failed_job.raw_llm_output = json.dumps(raw_outputs, ensure_ascii=False) if raw_outputs else None
            failed_job.prompt_tokens = total_prompt_tokens
            failed_job.output_tokens = total_output_tokens
            failed_job.latency_ms = int((time.perf_counter() - started) * 1000)
            failed_job.error_message = str(exc)[:1000]
            db.commit()
            db.refresh(failed_job)
            job = failed_job
        raise

    db.refresh(job)
    db.refresh(patch)
    all_items = (
        db.query(ChangeItem)
        .filter(ChangeItem.patch_id == patch.id)
        .order_by(ChangeItem.sort_order.asc(), ChangeItem.created_at.asc())
        .all()
    )
    return job, all_items
