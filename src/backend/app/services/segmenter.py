"""
确定性标题树 + 行级编号切分器（segmenter）。

职责：
1. 将公告原文按非空行编号（L001, L002, ...），识别标题层级、三级项目符号（● / ○ / ■）、
   图片占位与寒暄/维护时间等非实质性套话（boilerplate）。
2. 追踪当前标题路径（heading_path）与上下文模式提示（inferred_mode）。
3. 按“不拆散同一 ● 一级条目”的原则，把实质性行打包成 150–700 字的小单元（SegmentUnit），
   大幅降低 LLM 在超长公告中“偷懒合并/漏行”的概率。
"""

from dataclasses import dataclass, field
import re
from typing import Literal

BlockKind = Literal["heading", "bullet", "text", "image", "boilerplate"]

MODE_TAG_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"【\s*全模式\s*】|^\s*[○●■\-]?\s*全模式\s*[:：]?$"), "all"),
    (re.compile(r"【\s*双模式\s*】|^\s*[○●■\-]?\s*双模式\s*[:：]?$"), "hazard,warfare"),
    (re.compile(r"【\s*烽火地带\s*】|^\s*[○●■\-]?\s*烽火地带\s*[:：]?$"), "hazard"),
    (re.compile(r"【\s*全面战场\s*】|^\s*[○●■\-]?\s*全面战场\s*[:：]?$"), "warfare"),
    (re.compile(r"【\s*黑潮爆破\s*】|^\s*[○●■\-]?\s*黑潮爆破(?:专项平衡)?\s*[:：]?$"), "black_tide"),
]

BOILERPLATE_PATTERNS: list[re.Pattern] = [
    re.compile(r"^(?:各位)?干员朋友们?好[:：!！]?$"),
    re.compile(r"^预计更新节奏如下[:：]?$"),
    re.compile(r"^(?:如您在更新期间遇到|以上(?:为|就是)本次|感谢(?:各位)?干员|祝(?:各位)?干员|三角洲行动(?:项目组|运营团队))"),
    re.compile(r"^赛季更新详细内容如下"),
    re.compile(r"^更新完成后，?将开启全新赛季"),
    re.compile(r"^我们计划于\d+月\d+日不停机更新"),
    re.compile(r"^\d+月\d+日(?:凌晨|上午|下午)?\d+:\d+.*?(?:关闭|开放.*端.*更新|应用商店|渠道商店)"),
    re.compile(r"^[（(](?:摘要存档|此为本地草稿示例)"),
]


@dataclass
class SourceBlock:
    id: str
    line_no: int
    text: str
    kind: BlockKind
    level: int = 0
    heading_path: list[str] = field(default_factory=list)
    parent_bullet: str | None = None
    inferred_mode: str | None = None

    @property
    def is_substantive(self) -> bool:
        return self.kind in ("bullet", "text")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "line_no": self.line_no,
            "text": self.text,
            "kind": self.kind,
            "level": self.level,
            "heading_path": self.heading_path,
            "parent_bullet": self.parent_bullet,
            "inferred_mode": self.inferred_mode,
        }


@dataclass
class SegmentUnit:
    unit_id: str
    heading_path: list[str]
    inferred_mode: str | None
    blocks: list[SourceBlock]
    parent_context: str | None = None

    @property
    def char_count(self) -> int:
        return sum(len(b.text) for b in self.blocks)


def _detect_heading(line: str) -> tuple[bool, int, str]:
    """返回 (是否标题, 层级 1-3, 去掉 # 后的标题文本)。"""
    md = re.match(r"^(#{1,4})\s+(.+)$", line)
    if md:
        return True, min(3, len(md.group(1))), md.group(2).strip()

    if len(line) <= 32 and re.match(r"^【[^】]+】$", line):
        return True, 2, line

    # 独立编号小节（如 "1、 新突击干员：..."、"一、全新段位玩法"），排除带 → 的数值行
    if len(line) <= 44 and "→" not in line and "。" not in line:
        if re.match(r"^[一二三四五六七八九十]+[、.．]\s*\S", line):
            return True, 3, line
        if re.match(r"^(?:\d+|[１２３４５６７８９０]+)[、.．]\s*\S", line):
            # 避免把 "5.56*45mm CINDER" 误判成编号标题
            if not re.match(r"^\d+\.\d+", line):
                return True, 2, line

    return False, 0, line


def _detect_bullet(line: str) -> tuple[bool, int]:
    if line.startswith("●"):
        return True, 1
    if line.startswith("○"):
        return True, 2
    if line.startswith("■"):
        return True, 3
    if re.match(r"^[-*•]\s+", line):
        return True, 1
    return False, 0


def _detect_mode_hint(text: str) -> str | None:
    for pat, mode in MODE_TAG_PATTERNS:
        if pat.search(text):
            return mode
    if "（烽火地带）" in text or "(烽火地带)" in text or "烽火地带" in text and len(text) <= 28:
        return "hazard"
    if "（全面战场）" in text or "(全面战场)" in text or "全面战场" in text and len(text) <= 28:
        return "warfare"
    if "（黑潮爆破）" in text or "(黑潮爆破)" in text or "黑潮爆破" in text and len(text) <= 28:
        return "black_tide"
    return None


def _is_boilerplate(line: str) -> bool:
    if line in ("[图片]", "[IMAGE]"):
        return False
    return any(p.search(line) for p in BOILERPLATE_PATTERNS)


def parse_source_blocks(raw_content: str) -> list[SourceBlock]:
    """将原文逐行转为带唯一 ID 与层级上下文的 SourceBlock 列表。"""
    blocks: list[SourceBlock] = []
    heading_stack: dict[int, str] = {}
    mode_stack: dict[int, str] = {}
    sub_bullet_mode: str | None = None
    last_l1_bullet: str | None = None

    def _effective_mode() -> str | None:
        if sub_bullet_mode:
            return sub_bullet_mode
        for lvl in sorted(mode_stack.keys(), reverse=True):
            return mode_stack[lvl]
        return None

    raw_lines = raw_content.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    line_no = 0
    for raw in raw_lines:
        text = re.sub(r"\s+", " ", raw.replace("\xa0", " ").replace("\u3000", " ")).strip()
        if not text:
            continue
        line_no += 1
        block_id = f"L{line_no:03d}"

        if text in ("[图片]", "[IMAGE]") or re.match(r"^!\[[^\]]*\]\([^)]+\)$", text):
            blocks.append(
                SourceBlock(
                    id=block_id,
                    line_no=line_no,
                    text=text,
                    kind="image",
                    heading_path=[heading_stack[k] for k in sorted(heading_stack)],
                    inferred_mode=_effective_mode(),
                )
            )
            continue

        is_head, h_level, h_text = _detect_heading(text)
        if is_head:
            heading_stack[h_level] = h_text
            for deeper in [k for k in heading_stack if k > h_level]:
                del heading_stack[deeper]
            # 清理同级与更深层的模式上下文，防止兄弟小节之间串模式（如 AZ3 串到 新增弹药）
            for deeper in [k for k in mode_stack if k >= h_level]:
                del mode_stack[deeper]
            sub_bullet_mode = None
            last_l1_bullet = None
            mode_hit = _detect_mode_hint(h_text)
            if mode_hit:
                mode_stack[h_level] = mode_hit
            blocks.append(
                SourceBlock(
                    id=block_id,
                    line_no=line_no,
                    text=h_text,
                    kind="heading",
                    level=h_level,
                    heading_path=[heading_stack[k] for k in sorted(heading_stack)],
                    inferred_mode=_effective_mode(),
                )
            )
            continue

        if _is_boilerplate(text):
            blocks.append(
                SourceBlock(
                    id=block_id,
                    line_no=line_no,
                    text=text,
                    kind="boilerplate",
                    heading_path=[heading_stack[k] for k in sorted(heading_stack)],
                    inferred_mode=_effective_mode(),
                )
            )
            continue

        is_bul, b_level = _detect_bullet(text)
        if is_bul:
            if b_level == 1:
                last_l1_bullet = text
                sub_bullet_mode = None
            elif b_level == 2:
                # 例如 "○ 烽火地带：" 切换当前 ● 子块内的模式提示
                sub_mode = _detect_mode_hint(text)
                if sub_mode and len(text) <= 12:
                    sub_bullet_mode = sub_mode
            blocks.append(
                SourceBlock(
                    id=block_id,
                    line_no=line_no,
                    text=text,
                    kind="bullet",
                    level=b_level,
                    heading_path=[heading_stack[k] for k in sorted(heading_stack)],
                    parent_bullet=last_l1_bullet if b_level > 1 else None,
                    inferred_mode=_effective_mode(),
                )
            )
            continue

        blocks.append(
            SourceBlock(
                id=block_id,
                line_no=line_no,
                text=text,
                kind="text",
                level=0,
                heading_path=[heading_stack[k] for k in sorted(heading_stack)],
                parent_bullet=last_l1_bullet,
                inferred_mode=_effective_mode(),
            )
        )

    return blocks


def group_into_units(
    blocks: list[SourceBlock],
    *,
    target_max_chars: int = 750,
    hard_max_chars: int = 1350,
) -> list[SegmentUnit]:
    """
    将实质性行按 heading_path 与 ● 一级条目边界聚合成小单元，
    确保 LLM 每次只面对几百字高密度上下文，不会漏行或粗暴合并。
    """
    units: list[SegmentUnit] = []
    # 先按 heading_path 切大段，再在段内按 L1 bullet 组打包
    substantive = [b for b in blocks if b.is_substantive]
    if not substantive:
        return units

    sections: list[list[SourceBlock]] = []
    for blk in substantive:
        if not sections or sections[-1][0].heading_path != blk.heading_path:
            sections.append([blk])
        else:
            sections[-1].append(blk)

    unit_idx = 0

    def _emit(chunk_blocks: list[SourceBlock], parent_ctx: str | None = None) -> None:
        nonlocal unit_idx
        if not chunk_blocks:
            return
        unit_idx += 1
        units.append(
            SegmentUnit(
                unit_id=f"U{unit_idx:03d}",
                heading_path=chunk_blocks[0].heading_path,
                inferred_mode=chunk_blocks[0].inferred_mode,
                blocks=chunk_blocks,
                parent_context=parent_ctx,
            )
        )

    for sec in sections:
        # 切为原子 L1 bullet 组（一个 ● 及其所有紧随的 ○ / ■ 子行）
        groups: list[list[SourceBlock]] = []
        for blk in sec:
            if not groups or (blk.kind == "bullet" and blk.level == 1):
                groups.append([blk])
            else:
                groups[-1].append(blk)

        buf: list[SourceBlock] = []
        buf_chars = 0

        for grp in groups:
            grp_chars = sum(len(b.text) for b in grp)
            if grp_chars > hard_max_chars:
                _emit(buf)
                buf, buf_chars = [], 0
                # 单个 L1 组过长时，按 L2 bullet 二次拆分并带上父 bullet 上下文
                parent_line = grp[0].text if grp[0].kind == "bullet" and grp[0].level == 1 else None
                sub_buf: list[SourceBlock] = []
                sub_chars = 0
                for b in grp:
                    is_l2_break = b.kind == "bullet" and b.level == 2 and sub_chars >= target_max_chars // 2
                    if (is_l2_break or sub_chars + len(b.text) > hard_max_chars) and sub_buf:
                        _emit(sub_buf, parent_ctx=parent_line)
                        sub_buf, sub_chars = [], 0
                    sub_buf.append(b)
                    sub_chars += len(b.text)
                _emit(sub_buf, parent_ctx=parent_line if len(sub_buf) < len(grp) else None)
                continue

            if buf and buf_chars + grp_chars > target_max_chars:
                _emit(buf)
                buf, buf_chars = [], 0
            buf.extend(grp)
            buf_chars += grp_chars

        _emit(buf)

    return units


def segment_announcement(raw_content: str) -> tuple[list[SourceBlock], list[SegmentUnit]]:
    blocks = parse_source_blocks(raw_content)
    units = group_into_units(blocks)
    return blocks, units
