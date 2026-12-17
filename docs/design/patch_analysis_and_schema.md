# 真实公告样本调研与演进式数据表设计（v0.1 → v1.0）

> **设计目标**：先看清《三角洲行动》真实更新公告的“脏数据与边界情况”，再设计一套 **v0.1 极简（仅 3 张表）**、但 **v0.2–v1.0 逐级加表时不推翻、不重写主表** 的数据库结构。

---

## 一、调研范围与 6 个关键发现

本次调研覆盖 2026 年《三角洲行动》多期公开平衡性调整样本，包括：
- **2026-12-10** S12「微光」赛季季中平衡性调整（混含暖冬节活动、纵横巅峰赛玩法、多模式武器/弹药调整）
- **2026-07-10** 干员战术平衡性专项调整（含官方设计意图说明）
- **历次烽火地带** 典型武器本体、配件改装、干员与地图机制改动记录

从真实样本中提炼出 **6 个最容易让新手“表结构设计翻车”的边界情况**：

| # | 真实公告中的现象（含样本举例） | 如果按直觉建表会踩的坑 | 我们的架构应对方案 |
| :--- | :--- | :--- | :--- |
| **1** | **模式不止 2 种，且会叠加**<br>样本中同时出现：`烽火地带`、`全面战场`、`黑潮爆破`、`双模式`、`全模式`（如 RM277 腰射精度 44→50 为全模式）。 | 用单一字符串枚举 `mode` 且只写 `hazard/warfare`，遇到“全模式”或“黑潮爆破”无法筛选，甚至把全面战场改动算进烽火地带。 | 用 `modes_json` 存储生效模式数组（如 `["hazard"]`、`["hazard","warfare"]`、`["all"]`）。前端筛「烽火地带」时，后端匹配包含 `"hazard"` **或** `"all"` 的条目。 |
| **2** | **干货与噪音高度混杂**<br>12月10日一篇公告里同时包含：暖冬节活动、新玩法「纵横巅峰赛」、平衡性调整、常规 Bug 修复。 | 直接全文入库会让行研看板被皮肤和活动刷屏，未来做 AI 检索也会引入大量噪音。 | AI 解析阶段新增 `is_balance_related` 与 `category`（`balance` / `mechanism` / `bugfix` / `content` / `event`），**默认过滤活动与商城噪音**，但完整原文仍保留在 `patches.raw_content` 中。 |
| **3** | **实体存在“父子从属”与“跨实体联动”**<br>• 从属：`K437` → `长矛手长枪管组合`；`深蓝` → `防爆套装`<br>• 联动：`5.56×45mm CINDER 燃烧弹` 针对 `露娜` 敌情透视新增内置冷却。 | 只存一个 `target_name`，搜“K437”找不到它的专属枪管改动，搜“露娜”漏掉燃烧弹对她的联动削弱。 | `change_items` 同时设 `target_name`、`target_type`、`parent_name`（所属枪械/干员/地图），并预留 `related_names_json`（v0.2 升级为正规多对多关联表）。 |
| **4** | **数值形态有 4 种，且“大≠强”**<br>• 精确数值：`KC17` 基础伤害 `30 → 31`<br>• **负数惩罚/反向指标**：`K437 长矛手长枪管` 操速惩罚 `-7 → -2`（变大=加强）；技能冷却缩短（变小=加强）<br>• 多段/定性：`M14` 多段射程衰减放缓（无单一数字）<br>• 机制重做：`深蓝` 固定减伤 → 动态护甲耐久损耗降低。 | 只建 `before_float` / `after_float` 会存不下定性和多段改动；用 `after > before` 自动判“加强”会把冷却缩短和操速惩罚误判。 | 拆成 **展示字段**（`value_before` / `value_after` 文本）+ **计算字段**（`value_before_num` / `value_after_num` / `delta_num` 可空数字）+ `value_type`（4 类）；**`direction` 由 AI 结合语义与人工审核共同决定**。 |
| **5** | **官方术语自身存在微小写法差异**<br>样本中同时出现“操控速度”和“操纵速度”，玩家黑话叫“操速”；枪名有时写 `KC17`，有时写 `KC17突击步枪`。 | 直接按原文分组，同一属性/同一把枪会分裂成多条记录。 | 同时保留 `attribute_raw`（忠实原文）与 `attribute_std`（标准化属性名，如统一为 `操控速度`）；v0.1 用轻量映射表，v0.2 接入完整 `glossary_terms` 黑话词典。 |
| **6** | **单句混合多条改动，且偶有“设计意图”**<br>• 如 CINDER 燃烧弹一句话同时写了“新增内置冷却”+“修复后坐力减益不生效”。<br>• 如 7月10日公告明写了“缓解战术道具挤压对枪空间”。 | 不拆分会导致一条记录既是削弱又是修复；丢掉设计意图会损失极高价值的策划思路证据。 | Prompt 强制要求**按“原子改动”拆分**（1 条 = 1 个对象 × 1 个属性/机制 × 1 种模式范围）；单设 `dev_intent` 字段沉淀官方设计意图。 |

---

## 二、演进式数据库全景（v0.1 → v1.0）

**核心设计原则**：整个系统的心脏是 `change_items`（原子改动条目表）。后续所有核心能力——时间轴、博主观点、AI 推理证据、版本复盘——**全都只做“外挂挂载”**，不修改 v0.1 已上线数据的含义。

```mermaid
erDiagram
    PATCHES ||--o{ CHANGE_ITEMS : "v0.1 拆分为"
    PATCHES ||--o{ PARSE_JOBS : "v0.1 AI解析留痕"

    ENTITIES ||--o{ CHANGE_ENTITY_LINKS : "v0.2 标准化关联"
    CHANGE_ITEMS ||--o{ CHANGE_ENTITY_LINKS : "v0.2 关联主体与联动体"
    ENTITIES ||--o{ ENTITY_STATS : "v0.2 版本数值快照"
    ENTITIES ||--o{ GLOSSARY_TERMS : "v0.2 黑话别名"

    CREATORS ||--o{ CREATOR_SOURCES : "v0.3 发布视频或图文"
    CREATOR_SOURCES ||--o{ CREATOR_OPINIONS : "v0.3 抽取观点"
    PATCHES ||--o{ CREATOR_OPINIONS : "v0.3 针对版本"
    CHANGE_ITEMS ||--o{ CREATOR_OPINIONS : "v0.3 挂载单条改动"
    ENTITIES ||--o{ CREATOR_OPINIONS : "v0.3 评价实体"

    PATCHES ||--o{ PREDICTIONS : "v0.4 基于版本基准"
    PREDICTIONS ||--o{ PREDICTION_REVIEWS : "v1.0 上线后复盘"
```

---

## 三、v0.1 立即落地的核心表（仅 3 张）

v0.1 采用 **SQLite**（单个本地文件，零安装成本），所有字段类型和语法都按 **“未来可无痛迁移至 PostgreSQL”** 编写（主键用字符串 UUID，JSON 字段以 `_json` 结尾，时间统一用 ISO 8601 UTC 字符串）。

> [!NOTE]
> v0.1 不单独建 `users`（用户登录）表，管理后台仅通过 `.env` 中的单个 `ADMIN_TOKEN` 口令保护，把复杂度降到最低。

### 1. `patches`（官方公告主表）
存每一篇原始官方公告的元信息、原文与发布状态。

```sql
CREATE TABLE patches (
    id              TEXT PRIMARY KEY,              -- UUID
    game_code       TEXT NOT NULL DEFAULT 'df',    -- 预留多游戏扩展（df = 三角洲行动）
    server          TEXT NOT NULL DEFAULT 'cn',    -- cn(国服) / global(国际服)
    season_code     TEXT,                          -- 如 S12（可空，部分热更不强绑定）
    season_name     TEXT,                          -- 如 微光
    patch_type      TEXT NOT NULL,                 -- season / mid_season / balance_special / hotfix / other
    release_stage   TEXT NOT NULL DEFAULT 'current', -- upcoming(下版本预告) / current(当前版本) / archive(历史归档，仅版本档案页可见)
    title           TEXT NOT NULL,                 -- 公告标题
    patch_date      TEXT NOT NULL,                 -- 生效/发布日期 YYYY-MM-DD（便于按时间倒序）
    source_url      TEXT,                          -- 官方原文链接（强建议填写，保证可追溯）
    raw_content     TEXT NOT NULL,                 -- 公告完整原文（留档防丢，支持重新解析）
    summary         TEXT,                          -- 一句话版本速览（AI 生成，人工可改）
    status          TEXT NOT NULL DEFAULT 'draft', -- draft(草稿) / published(已发布) / archived(归档)
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);

CREATE INDEX idx_patches_date_status ON patches (patch_date DESC, status);
```

### 2. `change_items`（原子改动条目表 — 系统心脏）
存 AI 从公告中拆解并经你人工核对后的每一条独立改动。

```sql
CREATE TABLE change_items (
    id                TEXT PRIMARY KEY,            -- UUID
    patch_id          TEXT NOT NULL REFERENCES patches(id) ON DELETE CASCADE,
    sort_order        INTEGER NOT NULL DEFAULT 0,  -- 保留原文大致顺序

    -- 1. 分类与模式
    category          TEXT NOT NULL,               -- balance / mechanism / bugfix / content / event
    modes_json        TEXT NOT NULL,               -- JSON数组: ["hazard"], ["hazard","warfare"], ["all"]
    target_type       TEXT NOT NULL,               -- weapon / attachment / ammo / armor / collectible(收集品) / operator / map / system / ai_npc / other

    -- 2. 改动对象（v0.1 存文本，v0.2 通过外键绑定标准实体表）
    parent_name       TEXT,                        -- 从属父级：如 K437突击步枪、深蓝、巴克什（可空）
    target_name       TEXT NOT NULL,               -- 主体名称：如 长矛手长枪管组合、防爆套装、KC17突击步枪
    related_names_json TEXT NOT NULL DEFAULT '[]', -- 跨实体联动：如 ["露娜"]
    entity_id         TEXT,                        -- [v0.2 预留外键] 指向 entities.id

    -- 3. 属性与数值
    attribute_raw     TEXT NOT NULL,               -- 原文属性/维度描述：如 操控速度惩罚 / 敌情透视内置冷却
    attribute_std     TEXT,                        -- 标准化属性名：如 操控速度 / 基础伤害 / 护甲伤害 / 射程衰减 / 机制
    value_type        TEXT NOT NULL,               -- exact(精确) / multi_stage(多段) / qualitative(定性) / mechanic(机制)
    value_before      TEXT,                        -- 展示用改动前文本：如 "-7" / "30" / "固定高额减伤"
    value_after       TEXT,                        -- 展示用改动后文本：如 "-2" / "31" / "动态护甲耐久损耗降低"
    unit              TEXT,                        -- 单位：点 / 倍 / 发 / 米 / 秒 / %（可空）
    value_before_num  REAL,                        -- [v0.4 预留计算] 精确数值前（仅 exact 时填）
    value_after_num   REAL,                        -- [v0.4 预留计算] 精确数值后
    delta_num         REAL,                        -- [v0.4 预留计算] after - before

    -- 4. 语义判定与证据
    direction         TEXT NOT NULL,               -- buff(加强) / nerf(削弱) / adjust(平调) / rework(重做) / new(新增) / fix(修复)
    impact_level      TEXT NOT NULL DEFAULT 'mid', -- low / mid / high（行研重要度，可人工标注）
    change_summary    TEXT NOT NULL,               -- 一句话人话摘要（卡片主标题）
    dev_intent        TEXT,                        -- 官方设计意图（若原文提及）
    raw_snippet       TEXT NOT NULL,               -- 原文对应摘录（证据锚点）
    research_note     TEXT,                        -- 你的个人行研批注（可留空）
    is_note_public    INTEGER NOT NULL DEFAULT 0,  -- 0=仅后台自己可见(默认防误泄), 1=前台对外公开展示

    -- 5. 审核状态
    is_verified       INTEGER NOT NULL DEFAULT 0,  -- 0=AI初稿待核对, 1=已人工确认
    is_visible        INTEGER NOT NULL DEFAULT 1,  -- 1=前台展示（含 content 新增实装内容）, 0=隐藏（仅 event 活动/外观噪音默认隐藏）
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL
);

CREATE INDEX idx_changes_patch ON change_items (patch_id);
CREATE INDEX idx_changes_filter ON change_items (target_type, direction, is_visible);
CREATE INDEX idx_changes_target ON change_items (target_name, parent_name);
```

### 3. `parse_jobs`（AI 解析留痕表 — 你的评测集矿藏）
每次你点“AI 解析公告”，都把模型名、耗时、Token 消耗和**原始输出 JSON** 存下来。

> [!TIP]
> **简历加分小巧思**：对比 `parse_jobs.raw_llm_output`（AI 最初拆的结果）和 `change_items`（你人工修正后的最终结果），以后只需写 30 行 Python 脚本就能自动算出**「公告结构化解析字段准确率、direction 判定准确率、人工修改率」**——这是 AI 产品和 AI 开发简历上极硬核的工程指标！

```sql
CREATE TABLE parse_jobs (
    id              TEXT PRIMARY KEY,
    patch_id        TEXT NOT NULL REFERENCES patches(id) ON DELETE CASCADE,
    model_name      TEXT NOT NULL,                 -- 如 qwen-plus / deepseek-chat / gemini-2.5-flash
    prompt_version  TEXT NOT NULL,                 -- 如 v1.0，方便做 Prompt 迭代对比
    status          TEXT NOT NULL,                 -- running / success / failed
    raw_llm_output  TEXT,                          -- 模型原始 JSON 字符串
    parsed_count    INTEGER DEFAULT 0,             -- 拆出条目数
    prompt_tokens   INTEGER DEFAULT 0,
    output_tokens   INTEGER DEFAULT 0,
    latency_ms      INTEGER DEFAULT 0,
    error_message   TEXT,
    created_at      TEXT NOT NULL
);
```

---

## 四、v0.2 → v1.0 预留扩展表规划（暂不建表）

| 阶段 | 新增表 | 核心职责 | 与 v0.1 的衔接方式 |
| :--- | :--- | :--- | :--- |
| **v0.2** | `entities` / `entity_stats` / `change_entity_links` / `glossary_terms` | 统一标准实体名、记录武器/配件在某版本下的基础数值、支持黑话映射（如 `操速 → 操控速度`）。 | 写一次性脚本将 `change_items` 的 `target_name` 回填至 `entity_id` 与多对多关联表。 |
| **v0.3** | `creators` / `creator_sources` / `creator_opinions` | 存头部博主信息、视频链接与转写字幕、AI 抽取的结构化观点（立场/论据/时间戳）。 | `creator_opinions` 通过外键 `change_item_id` 直接挂到对应单条改动下方。 |
| **v0.4** | `predictions` + 向量索引（ChromaDB） | 存“假设性改动（What-If）”输入、Tool Calling 数值计算过程、检索证据与推理报告。 | 读取 `change_items` + `entity_stats` + `creator_opinions` 作为检索与计算输入。 |
| **v1.0** | `prediction_reviews` | 存版本上线后 1–2 周的真实梯队/环境结论，计算 AI 与各博主的预测命中率。 | 外键关联 `predictions.id` 与 `creator_opinions.id`。 |

---

## 五、真实样例验证：AI 解析期望输出

下面用 3 条真实风格的边界样本，验证我们的 Schema 能否严丝合缝接住：

### 样本 A：负数惩罚优化（检验“大≠强”防误判）
- **原文**：`[烽火地带] K437突击步枪：长矛手长枪管组合操控速度惩罚由 -7 优化至 -2。`
- **期望 JSON**：
```json
{
  "category": "balance",
  "modes": ["hazard"],
  "target_type": "attachment",
  "parent_name": "K437突击步枪",
  "target_name": "长矛手长枪管组合",
  "related_names": [],
  "attribute_raw": "操控速度惩罚",
  "attribute_std": "操控速度",
  "value_type": "exact",
  "value_before": "-7",
  "value_after": "-2",
  "unit": "点",
  "value_before_num": -7,
  "value_after_num": -2,
  "delta_num": 5,
  "direction": "buff",
  "change_summary": "长矛手长枪管操控速度惩罚减轻（-7 → -2），举镜更轻便"
}
```

### 样本 B：全模式 + 跨实体联动 + Bug 修复混合（检验原子拆分）
- **原文**：`[全模式] 5.56×45mm CINDER 燃烧弹：针对露娜敌情透视效果新增内置冷却时间，并修复了后坐力减益不生效的问题。`
- **期望 JSON（拆成 2 条！）**：
```json
[
  {
    "category": "balance",
    "modes": ["all"],
    "target_type": "ammo",
    "parent_name": null,
    "target_name": "5.56×45mm CINDER 燃烧弹",
    "related_names": ["露娜"],
    "attribute_raw": "触发露娜敌情透视内置冷却",
    "attribute_std": "机制",
    "value_type": "mechanic",
    "value_before": "无内置冷却",
    "value_after": "新增内置冷却时间",
    "direction": "nerf",
    "change_summary": "限制燃烧弹与露娜敌情透视的联动频率，新增内置冷却"
  },
  {
    "category": "bugfix",
    "modes": ["all"],
    "target_type": "ammo",
    "parent_name": null,
    "target_name": "5.56×45mm CINDER 燃烧弹",
    "related_names": [],
    "attribute_raw": "后坐力减益生效异常",
    "attribute_std": "后坐力控制",
    "value_type": "mechanic",
    "value_before": "减益不生效",
    "value_after": "修复为正常生效",
    "direction": "fix",
    "change_summary": "修复后坐力减益未生效的 Bug（实战等效削弱）"
  }
]
```

### 样本 C：多段定性文案（检验非数字改动）
- **原文**：`[烽火地带] M14射手步枪：调整多段射程衰减倍率，远距离伤害衰减放缓。`
- **期望 JSON**：`value_type = "qualitative"`，三个 `_num` 字段留 `null`，`value_before = "原多段衰减"`，`value_after = "远距离衰减放缓"`，`direction = "buff"`。
