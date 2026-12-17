"""
parser v2.0：高召回率混合信息抽取流水线（规则预切分 + 小单元 LLM 抽取 + 行号溯源 + 自动审计与定向补抽）。

分工原则：
- 规则（segmenter.py / auditor.py）：确定性切分、行号编号 L001..Lnnn、覆盖率统计、型号/关键实体漏项检测。
- 云端 LLM（OpenAI 兼容 SDK，默认 DeepSeek）：语义理解、原子拆分、倾向判定（大≠强）、设计意图识别、摘要。
"""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import re
import time

from openai import OpenAI
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ChangeItem, ParseJob, Patch, utc_now_iso
from app.schemas import LLMChangeItem, LLMParsePayload
from app.services.auditor import audit_parse_result
from app.services.segmenter import SegmentUnit, segment_announcement

PROMPT_VERSION = "v2.0"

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
    "后座力": "后坐力控制",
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

SYSTEM_PROMPT = """你是《三角洲行动》版本更新公告的高召回率结构化解析引擎。请将输入的公告片段（每一行都有唯一编号 Lxxx）拆解为**严格 JSON**，不要输出任何额外说明或 Markdown 代码块。

输出格式：
{
  "items": [
    {
      "category": "content | balance | mechanism | bugfix | event",
      "modes": ["hazard"],
      "target_type": "weapon | attachment | ammo | armor | collectible | operator | map | system | ai_npc | other",
      "parent_name": "从属父级名称（如配件所属枪械、技能所属干员、据点所属地图），无则为 null",
      "target_name": "改动主体名称（必须保留完整型号/代号，如 .300BLK TIV、5.56*45mm CINDER、AN94突击步枪）",
      "related_names": ["跨实体联动对象，例如某弹药影响露娜透视时填 ['露娜']"],
      "attribute_raw": "原文属性或维度",
      "attribute_std": "标准化属性名（操控速度/基础伤害/护甲伤害/射程衰减/腰射精度/后坐力控制/据枪稳定性/爆头倍率/弹匣容量/冷却时间/新增干员/新增武器/新增弹药/新增配件/新增地图/新增玩法/新增收集品/机制）",
      "value_type": "exact | multi_stage | qualitative | mechanic",
      "value_before": "改动前展示文本，无则为 null",
      "value_after": "改动后展示文本，无则为 null",
      "unit": "单位（点/倍/发/米/秒/% 等），无则为 null",
      "value_before_num": null,
      "value_after_num": null,
      "delta_num": null,
      "direction": "buff | nerf | adjust | rework | new | fix",
      "impact_level": "low | mid | high",
      "change_summary": "一句话清晰人话摘要（保留玩家易懂特性词，如引爆弹可注明‘爆炸伤害/引爆弹’）",
      "dev_intent": "官方明确提到的设计意图/引言原因，无则为 null",
      "raw_snippet": "对应的原文摘录",
      "source_block_ids": ["L077", "L078"]
    }
  ],
  "ignored_blocks": [
    { "block_id": "L012", "reason": "外观活动/过渡说明/纯背景台词/纯排位重置说明" }
  ]
}

必须严格遵守的核心规则（召回率第一）：
1. **每一行 Lxxx 必须有明确去向**：输入中的每一条编号行，**要么**出现在至少一条 item 的 `source_block_ids` 中，**要么**登记在 `ignored_blocks` 中并写明理由。**绝对不允许默默跳过任何一行！**
2. **严禁合并并列具体实体**：
   - 如“新增 .300BLK TIV、.300BLK TTV、5.56*45mm CINDER、9*19mm 7N30、5.45mm SPALL”，必须拆成 **5 条独立 item**，不能压缩成“新增 5 种弹药”。
   - 同一新增实体的多条属性介绍子行（如 TIV 的 5 行说明）可以合并为 **1 条 item**，但必须把全部 6 个 `Lxxx` 都放进 `source_block_ids`。
   - 同一武器/干员下的多条**独立平衡改动**（如 `基础伤害：30 → 31`、`射程衰减放缓`）应分别拆成独立 item。
   - 一句话同时含“平衡改动 + Bug 修复”必须拆成 2 条。
3. **必须保留完整型号与代号**：如 `.300BLK TIV`、`TTV`、`CINDER`、`7N30`、`SPALL`、`AN94`、`M250`、`SR25`、`PKM`，不得省去后缀。
4. **必须收录新增实装玩法内容**：新干员、新武器、新弹药、新配件/套件、新收集品、新地图/地图焕新、新玩法模式标记 `category="content"`、`direction="new"`（或 `rework`）。注意：即使新子弹/新配件写在“活动说明”小节里，只要是实装的玩法道具/装备，也要标 `content` 收录！纯皮肤/外观/签到/商城礼包标 `ignored_blocks` 或 `category="event"`。
5. **禁止盲目按数字大小判加强/削弱**：
   - 操控速度惩罚 `-7 → -2` 是 **buff**；技能冷却缩短是 **buff**；每层伤害间隔 `1秒 → 1.5秒` 是 **nerf**；最大层数 `5 → 4` 是 **nerf**；修复减益不生效标 **fix**（摘要注明实战等效削弱）。
6. **模式继承**：modes 只能取 `hazard`(烽火地带)、`warfare`(全面战场)、`black_tide`(黑潮爆破)、`all`(全模式)。参考输入提供的“标题路径”和“推断模式”，若行内另有明确标注则以行内为准。
7. **数值字段**：仅 `value_type == "exact"` 时填 `value_before_num` / `value_after_num` / `delta_num`（纯数字），否则均为 `null`。
"""


@dataclass
class LLMCallResult:
    content: str
    prompt_tokens: int = 0
    output_tokens: int = 0


LLMCaller = Callable[[str, str], LLMCallResult]


class ParserConfigError(ValueError):
    """LLM API 未配置或配置无效。"""


def split_announcement(text: str, max_chars: int = 750) -> list[str]:
    """向后兼容辅助函数：按标题树切分并返回每段纯文本。"""
    from app.services.segmenter import group_into_units, parse_source_blocks

    blocks = parse_source_blocks(text)
    units = group_into_units(blocks, target_max_chars=max_chars, hard_max_chars=max_chars * 2)
    return ["\n".join(b.text for b in u.blocks) for u in units] or [text.strip()]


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


def _normalize_item(item: LLMChangeItem, patch_id: str, sort_order: int, valid_block_ids: set[str]) -> ChangeItem:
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
    block_ids = list(
        dict.fromkeys(str(b).strip() for b in item.source_block_ids if str(b).strip() in valid_block_ids)
    )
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
        source_block_ids_json=json.dumps(block_ids, ensure_ascii=False),
        research_note=None,
        is_note_public=0,
        is_verified=0,
        is_visible=is_visible,
        created_at=now,
        updated_at=now,
    )


def _format_unit_prompt(
    patch: Patch,
    unit: SegmentUnit,
    *,
    retry_missing_ids: list[str] | None = None,
    retry_warnings: list[dict] | None = None,
) -> str:
    path_str = " > ".join(unit.heading_path) if unit.heading_path else "（顶层）"
    mode_hint = unit.inferred_mode or "未指定（请结合上下文判断，若全模式适用填 ['all']）"
    lines = [
        f"公告标题：{patch.title}",
        f"发布日期：{patch.patch_date}",
        f"当前单元：{unit.unit_id}",
        f"标题路径：{path_str}",
        f"推断模式：{mode_hint}",
    ]
    if unit.parent_context:
        lines.append(f"所属父级条目：{unit.parent_context}")

    if retry_missing_ids or retry_warnings:
        lines.append("")
        lines.append("【定向补抽指令】上一次解析漏掉了以下内容，请**仅补充**遗漏的条目或补登记 ignored_blocks（不要重复输出已正确抽取的条目）：")
        if retry_missing_ids:
            lines.append(f"- 未覆盖行号：{', '.join(retry_missing_ids)}")
        if retry_warnings:
            for w in retry_warnings:
                lines.append(f"- {w['block_id']} 漏掉关键型号/实体：{', '.join(w['missing_tokens'])}")

    lines.append("")
    lines.append("带编号原文：")
    for blk in unit.blocks:
        lines.append(f"{blk.id}: {blk.text}")
    return "\n".join(lines)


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


def _run_unit(
    invoke: LLMCaller,
    patch: Patch,
    unit: SegmentUnit,
    *,
    retry_missing_ids: list[str] | None = None,
    retry_warnings: list[dict] | None = None,
) -> tuple[str, LLMParsePayload, int, int, str]:
    prompt = _format_unit_prompt(
        patch, unit, retry_missing_ids=retry_missing_ids, retry_warnings=retry_warnings
    )
    res = invoke(SYSTEM_PROMPT, prompt)
    payload = LLMParsePayload.model_validate(json.loads(extract_json_text(res.content)))
    return unit.unit_id, payload, res.prompt_tokens, res.output_tokens, res.content


def _row_to_audit_dict(row: ChangeItem) -> dict:
    return {
        "id": row.id,
        "target_name": row.target_name,
        "parent_name": row.parent_name,
        "attribute_raw": row.attribute_raw,
        "change_summary": row.change_summary,
        "value_before": row.value_before,
        "value_after": row.value_after,
        "raw_snippet": row.raw_snippet,
        "source_block_ids_json": row.source_block_ids_json,
    }


def _dedupe_new_items(existing: list[LLMChangeItem], incoming: list[LLMChangeItem]) -> list[LLMChangeItem]:
    seen = {
        (
            it.target_name.strip().lower(),
            it.attribute_raw.strip().lower(),
            tuple(sorted(it.source_block_ids)),
        )
        for it in existing
    }
    added: list[LLMChangeItem] = []
    for it in incoming:
        key = (
            it.target_name.strip().lower(),
            it.attribute_raw.strip().lower(),
            tuple(sorted(it.source_block_ids)),
        )
        if key not in seen:
            seen.add(key)
            added.append(it)
    return added


def parse_patch_with_llm(
    db: Session,
    patch: Patch,
    *,
    replace_unverified: bool = True,
    replace_all: bool = False,
    block_ids: list[str] | None = None,
    enable_retry: bool = True,
    max_workers: int | None = None,
    caller: LLMCaller | None = None,
) -> tuple[ParseJob, list[ChangeItem], dict]:
    """
    v2.0 混合抽取流程：
    1. 使用 segmenter 将 patch.raw_content 切为编号行与小单元。
    2. 对每个单元并行调用 LLM 抽取 items 与 ignored_blocks（支持 block_ids 定向补抽）。
    3. 调用 auditor 计算行级覆盖率与型号漏项告警；若存在遗漏且 enable_retry=True，
       对受影响单元执行最多 1 轮定向补抽并合并。
    4. 写入 change_items（含 source_block_ids_json）与 parse_jobs（含 audit_json）。
    """
    from app.services.queries import get_latest_ignored_blocks

    invoke = caller or _default_llm_caller
    workers = max_workers if max_workers is not None else (1 if caller is not None else 4)
    is_targeted = bool(block_ids)
    target_block_set = {b.strip() for b in (block_ids or []) if b.strip()}

    # 预先验证配置，避免未配 Key 时先起线程池
    if caller is None:
        api_key = settings.llm_api_key.strip()
        if not api_key or api_key.startswith("replace_with_your_"):
            raise ParserConfigError(
                "尚未在 src/backend/.env 中配置有效的 LLM_API_KEY，请填入 DeepSeek（或其他 OpenAI 兼容）Key 后重试，或先使用「手动新增条目」。"
            )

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
    raw_outputs: list[dict] = []
    parsed_items: list[LLMChangeItem] = []
    ignored_map: dict[str, str] = {}
    if is_targeted:
        for prev in get_latest_ignored_blocks(db, patch.id):
            bid = str(prev.get("block_id") or "").strip()
            if bid and bid not in target_block_set:
                ignored_map[bid] = str(prev.get("reason") or "已忽略")

    total_prompt_tokens = 0
    total_output_tokens = 0
    unit_errors: list[str] = []

    try:
        blocks, all_units = segment_announcement(patch.raw_content)
        valid_block_ids = {b.id for b in blocks if b.is_substantive}
        target_units = (
            [u for u in all_units if any(b.id in target_block_set for b in u.blocks)]
            if is_targeted
            else all_units
        )
        scoped_block_ids = {b.id for u in target_units for b in u.blocks}

        def _consume_payload(uid: str, payload: LLMParsePayload, pt: int, ot: int, raw: str, phase: str) -> None:
            nonlocal total_prompt_tokens, total_output_tokens
            total_prompt_tokens += pt
            total_output_tokens += ot
            raw_outputs.append({"unit_id": uid, "phase": phase, "raw": raw})
            parsed_items.extend(_dedupe_new_items(parsed_items, payload.items))
            for ig in payload.ignored_blocks:
                bid = ig.block_id.strip()
                if bid in valid_block_ids:
                    ignored_map[bid] = ig.reason.strip() or "已忽略"

        if workers > 1 and len(target_units) > 1:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    (u, pool.submit(_run_unit, invoke, patch, u))
                    for u in target_units
                ]
                for u, fut in futures:
                    try:
                        uid, payload, pt, ot, raw = fut.result()
                        _consume_payload(uid, payload, pt, ot, raw, "pass1")
                    except Exception as exc:
                        unit_errors.append(f"{u.unit_id}: {exc}")
        else:
            for u in target_units:
                try:
                    uid, payload, pt, ot, raw = _run_unit(invoke, patch, u)
                    _consume_payload(uid, payload, pt, ot, raw, "pass1")
                except Exception as exc:
                    unit_errors.append(f"{u.unit_id}: {exc}")

        if not parsed_items and not ignored_map and unit_errors:
            raise RuntimeError("；".join(unit_errors[:3]))

        # 第一轮审计 + 最多 1 轮定向补抽
        if enable_retry and target_units:
            provisional_dicts = [
                {
                    "id": "",
                    "target_name": it.target_name,
                    "parent_name": it.parent_name,
                    "attribute_raw": it.attribute_raw,
                    "change_summary": it.change_summary,
                    "value_before": it.value_before,
                    "value_after": it.value_after,
                    "raw_snippet": it.raw_snippet,
                    "source_block_ids": it.source_block_ids,
                }
                for it in parsed_items
            ]
            # 定向补抽时也计入库里已有的条目
            if is_targeted:
                existing_rows = db.query(ChangeItem).filter(ChangeItem.patch_id == patch.id).all()
                provisional_dicts.extend(_row_to_audit_dict(r) for r in existing_rows)

            prelim_audit = audit_parse_result(
                patch.raw_content,
                provisional_dicts,
                [{"block_id": k, "reason": v} for k, v in ignored_map.items()],
                blocks=blocks,
            )
            miss_set = set(prelim_audit["missing_block_ids"]) & scoped_block_ids
            warn_by_bid: dict[str, list[dict]] = {}
            for w in prelim_audit["entity_warnings"]:
                if w["block_id"] in scoped_block_ids:
                    warn_by_bid.setdefault(w["block_id"], []).append(w)

            if miss_set or warn_by_bid:
                retry_tasks: list[tuple[SegmentUnit, list[str], list[dict]]] = []
                for u in target_units:
                    u_bids = [b.id for b in u.blocks]
                    u_miss = [bid for bid in u_bids if bid in miss_set]
                    u_warn = [w for bid in u_bids for w in warn_by_bid.get(bid, [])]
                    if u_miss or u_warn:
                        retry_tasks.append((u, u_miss, u_warn))

                for u, u_miss, u_warn in retry_tasks:
                    try:
                        uid, payload, pt, ot, raw = _run_unit(
                            invoke, patch, u, retry_missing_ids=u_miss, retry_warnings=u_warn
                        )
                        _consume_payload(uid, payload, pt, ot, raw, "retry")
                    except Exception as exc:
                        unit_errors.append(f"{u.unit_id}(retry): {exc}")

        # 清理旧草稿（定向补抽不删除已有条目）
        if not is_targeted:
            if replace_all:
                db.execute(delete(ChangeItem).where(ChangeItem.patch_id == patch.id))
            elif replace_unverified:
                db.execute(
                    delete(ChangeItem).where(ChangeItem.patch_id == patch.id, ChangeItem.is_verified == 0)
                )

        existing_count = db.query(ChangeItem).filter(ChangeItem.patch_id == patch.id).count()
        new_rows: list[ChangeItem] = []
        for offset, llm_item in enumerate(parsed_items):
            row = _normalize_item(llm_item, patch.id, existing_count + offset + 1, valid_block_ids)
            db.add(row)
            new_rows.append(row)
        db.flush()

        all_items = (
            db.query(ChangeItem)
            .filter(ChangeItem.patch_id == patch.id)
            .order_by(ChangeItem.sort_order.asc(), ChangeItem.created_at.asc())
            .all()
        )

        # 生成最终审计报告
        ignored_list = [{"block_id": k, "reason": v} for k, v in sorted(ignored_map.items())]
        final_audit = audit_parse_result(
            patch.raw_content,
            [_row_to_audit_dict(r) for r in all_items],
            ignored_list,
            blocks=blocks,
        )

        if not patch.summary and all_items:
            highlights = [
                it.change_summary for it in all_items if it.is_visible == 1 and it.impact_level == "high"
            ][:3] or [it.change_summary for it in all_items if it.is_visible == 1][:3]
            if highlights:
                patch.summary = "；".join(highlights)
                patch.updated_at = utc_now_iso()

        job.status = "success"
        job.raw_llm_output = json.dumps(raw_outputs, ensure_ascii=False)
        job.audit_json = json.dumps(final_audit, ensure_ascii=False)
        job.parsed_count = len(new_rows)
        job.prompt_tokens = total_prompt_tokens
        job.output_tokens = total_output_tokens
        job.latency_ms = int((time.perf_counter() - started) * 1000)
        if unit_errors:
            job.error_message = f"部分单元重试后仍失败（{len(unit_errors)}）：" + "；".join(unit_errors[:3])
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
    return job, all_items, final_audit
