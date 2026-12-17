# Parser v2.0 设计文档：高召回率混合信息抽取与漏项审计

- **日期**：2026-12-17
- **状态**：已实现并上线（对应 `PROMPT_VERSION = "v2.0"`）
- **背景**：v0.1 初版仅靠 3500 字粗切块 + 单次 LLM 自由抽取，无正文抓取层、无行级溯源、无覆盖率校验；长公告中 LLM 易将并列实体（如 S12 的 5 种新弹药 `.300BLK TIV`/`TTV`/`CINDER`/`7N30`/`SPALL`）压缩合并或静默遗漏。

## 一、实测公告数据特征（2026-12-17 实验）

| 来源 / 版本 | 原始形态 | 清洗后规模 | 关键发现 |
| :--- | :--- | :--- | :--- |
| Steam `S12` 11-05 赛季开启 | `data-partnereventstore` BBCode（17,426 字符） | **487 行 / 11,470 字**，409 有效行，切为 **53 个小单元** | 8 张配图均为宣传横幅；所有数值/弹药/干员/收集品为纯文本；与国服中文完全一致（含 iOS/鸿蒙说明）。 |
| Steam `S12` 12-10 季中更新 | `data-partnereventstore` BBCode（7,110 字符） | **171 行 / 4,263 字**，135 有效行，切为 **26 个小单元** | 6 张配图均为横幅；注意部分新武器配件与限定子弹（如 `9*19mm 7N30`、`M250 磐石供弹弹舱`）写在底部活动小节中，因此不能按标题整段跳过活动区。 |
| 国服 `df.qq.com` `newsdetail.html` | 前端 JS 动态渲染（11 KB 空壳） | 无法直接 HTTP 抓取 | 抓取层返回友好提示：建议改用 Steam 中文同步直链一键拉取，或在浏览器 `Ctrl+A` 复制粘贴。 |

## 二、三层混合架构（Hybrid IE）

```text
官方链接 / 原文
  │
  ▼ [1] fetcher.py（白名单域名校验 + Steam BBCode → Markdown）
  │     输出保留 #/##/### 标题层级与 ●/○/■ 三级列表；图片记为 [图片] 并计数
  ▼ [2] segmenter.py（确定性 Python 规则）
  │     • 逐非空行编号 L001..Lnnn
  │     • 维护 heading_stack 与 mode_stack（同级/深层切换清空，防止兄弟小节串模式）
  │     • 识别 boilerplate（寒暄/维护时间）不计入漏项分母
  │     • 按“不拆散 ● 一级条目”聚合成 ~150–750 字小单元 SegmentUnit
  ▼ [3] parser.py v2.0（云端 LLM，ThreadPoolExecutor 4 并发）
  │     • 每行 Lxxx 必须有明确去向：进入 item.source_block_ids 或 ignored_blocks（附原因）
  │     • 严禁合并并列具体实体；保留完整型号/代号；content 默认可见、仅 event 默认隐藏
  ▼ [4] auditor.py（纯确定性 Python 规则，0 额外 Token）
  │     • 行级覆盖率 = (已抽取行数 + 已忽略行数) / 有效总行数
  │     • 未出现在两者的行 → missing（标红）
  │     • 正则提取字母+数字型号（如 AN94、300BLK、7N30）、纯大写代号（TIV/TTV/CINDER/SPALL）
  │       与关键中文名词（引爆弹/灼烧弹/穿甲弹/步枪/配件/收集品）→ 未出现在关联条目则告警
  ▼ [5] 定向补抽（Targeted Retry，最多自动 1 轮）
  │     • 仅把 missing / warning 所在的小单元发回 LLM 补充遗漏，避免全篇重跑
  ▼ [6] /admin 覆盖率三色对照面板（CoveragePanel.tsx）
        • 绿=已抽取 / 灰=已忽略 / 红=未覆盖 / 黄=型号告警
        • 支持单行一键「转手动」或「补抽」
```

## 三、数据库增量字段（自动幂等迁移）

- `change_items.source_block_ids_json`（`TEXT NOT NULL DEFAULT '[]'`）：记录该条目对应的原文行号数组（如 `["L076","L077","L078"]`）。
- `parse_jobs.audit_json`（`TEXT`）：持久化该次解析的完整审计报告；`GET /api/admin/patches/{id}/audit` 会结合当前数据库中的最新条目与 `ignored_blocks` 实时重算覆盖率。

## 四、模块职责边界（为什么不用纯 LLM 或纯规则）

- **纯 LLM**：长文下召回率不稳定，容易偷懒压缩，且漏掉后静默无感知。
- **纯规则/正则**：无法理解复杂语义（如 `-7 → -2` 是加强、`每1秒→每1.5秒` 是削弱、跨实体联动）。
- **混合方案**：**规则负责“绝不漏行”与“精确核对型号”，LLM 负责“读懂语义与结构化”**；同时 `parse_jobs` 留痕可用于后续计算不同 Prompt/模型的 Precision / Recall 与人工修改率。
