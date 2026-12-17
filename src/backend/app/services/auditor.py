"""
漏项自动审计器（Coverage & Entity Recall Auditor）。

纯确定性 Python 规则（0 额外 LLM Token）：
1. 行级覆盖率：检查每一条实质性原文行（bullet/text）是否要么被至少一条 change_item 引用
   （source_block_ids），要么被显式登记在 ignored_blocks 并给出理由。
   两者皆无 -> 标记为 missing（疑似漏提取）。
2. 型号/关键实体一致性：用正则提取原文中的武器/弹药/配件代号（如 .300BLK、TIV、TTV、
   CINDER、7N30、SPALL、AN94、M250、RM277）与关键中文名词（如 引爆弹、灼烧弹、收集品）；
   若某行已标为 covered，但对应生成的 change_items 中却完全没出现该代号 -> 触发 entity_warning。
"""

import json
import re
from typing import Iterable

from app.services.segmenter import SourceBlock, parse_source_blocks

# 提取字母+数字组合型号（如 AN94, .300BLK, 7N30, M250, RM277, KC-17, AKS-74U, PSG-1, AZ3）
ALNUM_CODE_RE = re.compile(r"(?<![A-Za-z0-9])\.?[A-Za-z0-9]+(?:[-*.][A-Za-z0-9]+)*(?![A-Za-z0-9])")
# 纯大写短代号（如 TIV, TTV, CINDER, SPALL, SVCH, PKM, HVK, SVD, AUG）
UPPER_CODE_RE = re.compile(r"(?<![A-Za-z])[A-Z]{3,10}(?![A-Za-z])")
# 关键中文实体后缀（弹药/枪械/配件/装备）
CN_ENTITY_RE = re.compile(
    r"[\u4e00-\u9fff]{1,6}(?:引爆弹|灼烧弹|燃烧弹|穿甲弹|爆炸弹|霰弹|狙击弹|温压弹|步枪|冲锋枪|狙击枪|射手步枪|战斗步枪|机枪|霰弹枪|手枪|枪管|枪托|握把|弹匣|弹舱|消音器|瞄准镜|套件|收集品)"
)

IGNORE_UPPER_TOKENS = {
    "GTI",
    "FPS",
    "DPS",
    "TTK",
    "ADS",
    "PVE",
    "PVP",
    "PDF",
    "APP",
    "IOS",
    "PC",
    "VS",
    "HTTP",
    "HTTPS",
    "URL",
    "JSON",
    "IMAGE",
    "DLC",
    "S12",
    "S11",
    "S10",
    "UI",
    "HUD",
    "AI",
    "NPC",
    "MVP",
    "KO",
}

IGNORE_CN_TOKENS = {
    "专属收集品",
    "品质收集品",
    "新增收集品",
    "等收集品",
    "红色品质收集品",
    "预选收集品",
    "炫彩收集品",
    "配套弹药",
    "全新弹药",
    "限定子弹",
}


def extract_key_tokens(text: str) -> list[str]:
    tokens: list[str] = []

    for m in ALNUM_CODE_RE.finditer(text):
        tok = m.group(0).strip(".")
        # 必须同时含字母与数字，排除纯数字（如 12、2026）与纯单位（如 50m）
        if len(tok) < 3:
            continue
        has_alpha = any(c.isalpha() for c in tok)
        has_digit = any(c.isdigit() for c in tok)
        if not (has_alpha and has_digit):
            continue
        if re.match(r"^\d+(?:mm|m|s|ms|cm|kg|g|hz|fps)$", tok, flags=re.I):
            continue
        if re.match(r"^S\d+$", tok, flags=re.I):
            continue
        if tok not in tokens:
            tokens.append(tok)

    for m in UPPER_CODE_RE.finditer(text):
        tok = m.group(0)
        if tok in IGNORE_UPPER_TOKENS:
            continue
        if any(tok in existing for existing in tokens):
            continue
        if tok not in tokens:
            tokens.append(tok)

    for m in CN_ENTITY_RE.finditer(text):
        tok = m.group(0)
        # 剥掉形容词定语（如 "级穿透水平的引爆弹" -> "引爆弹"）与常见动词前缀
        tok = re.sub(r"^.*的", "", tok)
        tok = re.sub(r"^(?:新增|使用|开启|移除|修复了|修复|拥有|全新|部分|以及|与|和|对|将|为|在|级穿透|水平)", "", tok)
        if len(tok) < 3 or tok in IGNORE_CN_TOKENS:
            continue
        if tok not in tokens:
            tokens.append(tok)

    return tokens


def _parse_block_ids(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except json.JSONDecodeError:
            pass
    return []


def audit_parse_result(
    raw_content: str,
    change_items: Iterable[dict],
    ignored_blocks: list[dict] | None = None,
    *,
    blocks: list[SourceBlock] | None = None,
) -> dict:
    """
    计算原文覆盖率与实体漏项告警。
    change_items 每项需包含：id, target_name, parent_name, attribute_raw,
    change_summary, value_before, value_after, raw_snippet, source_block_ids (或 source_block_ids_json)。
    """
    src_blocks = blocks if blocks is not None else parse_source_blocks(raw_content)
    block_to_items: dict[str, list[dict]] = {}
    for it in change_items:
        bids = _parse_block_ids(it.get("source_block_ids") or it.get("source_block_ids_json"))
        for bid in bids:
            block_to_items.setdefault(bid, []).append(it)

    ignored_map: dict[str, str] = {}
    for ig in ignored_blocks or []:
        bid = str(ig.get("block_id") or "").strip()
        if bid and bid not in block_to_items:
            ignored_map[bid] = str(ig.get("reason") or "已忽略").strip()

    substantive_count = 0
    covered_ids: list[str] = []
    ignored_out: list[dict] = []
    missing_ids: list[str] = []
    entity_warnings: list[dict] = []
    annotated_blocks: list[dict] = []

    for blk in src_blocks:
        if not blk.is_substantive:
            annotated_blocks.append(
                {
                    **blk.to_dict(),
                    "status": blk.kind,
                    "reason": None,
                    "change_item_ids": [],
                    "warnings": [],
                }
            )
            continue

        substantive_count += 1
        linked = block_to_items.get(blk.id, [])
        if linked:
            covered_ids.append(blk.id)
            corpus = " ".join(
                str(x or "")
                for it in linked
                for x in (
                    it.get("target_name"),
                    it.get("parent_name"),
                    it.get("attribute_raw"),
                    it.get("change_summary"),
                    it.get("value_before"),
                    it.get("value_after"),
                )
            ).lower()
            # 忽略连字符/星号/空格微小差异（例如 AN-94 vs AN94）
            corpus_norm = re.sub(r"[-*\s×·]", "", corpus)
            key_tokens = extract_key_tokens(blk.text)
            missing_tokens: list[str] = []
            for tok in key_tokens:
                tok_low = tok.lower()
                tok_norm = re.sub(r"[-*\s×·]", "", tok_low)
                if tok_low not in corpus and tok_norm not in corpus_norm:
                    missing_tokens.append(tok)

            blk_warnings: list[str] = []
            if missing_tokens:
                msg = f"原文含关键型号/实体未出现在生成条目中：{', '.join(missing_tokens[:5])}"
                blk_warnings.append(msg)
                entity_warnings.append(
                    {
                        "block_id": blk.id,
                        "missing_tokens": missing_tokens,
                        "reason": msg,
                        "snippet": blk.text[:160],
                    }
                )

            annotated_blocks.append(
                {
                    **blk.to_dict(),
                    "status": "covered",
                    "reason": None,
                    "change_item_ids": [str(it.get("id") or "") for it in linked if it.get("id")],
                    "warnings": blk_warnings,
                }
            )
        elif blk.id in ignored_map:
            reason = ignored_map[blk.id]
            ignored_out.append({"block_id": blk.id, "reason": reason})
            annotated_blocks.append(
                {
                    **blk.to_dict(),
                    "status": "ignored",
                    "reason": reason,
                    "change_item_ids": [],
                    "warnings": [],
                }
            )
        else:
            missing_ids.append(blk.id)
            annotated_blocks.append(
                {
                    **blk.to_dict(),
                    "status": "missing",
                    "reason": "未出现在任何改动条目或忽略清单中",
                    "change_item_ids": [],
                    "warnings": [],
                }
            )

    coverage_ratio = (
        round((len(covered_ids) + len(ignored_out)) / substantive_count, 4)
        if substantive_count > 0
        else 1.0
    )

    return {
        "total_blocks": len(src_blocks),
        "substantive_blocks": substantive_count,
        "covered_count": len(covered_ids),
        "ignored_count": len(ignored_out),
        "missing_count": len(missing_ids),
        "warning_count": len(entity_warnings),
        "coverage_ratio": coverage_ratio,
        "covered_block_ids": covered_ids,
        "ignored_blocks": ignored_out,
        "missing_block_ids": missing_ids,
        "entity_warnings": entity_warnings,
        "blocks": annotated_blocks,
    }
