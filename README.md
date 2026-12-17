# DeltaBrief（洲际简报）

《三角洲行动》更新情报与影响预测平台（优先聚焦「烽火地带」，数据层支持全模式隔离）。本项目采用**长期迭代、分版本上线**的方式开发（`v0.1 → v1.0`），所有源码、过程文档与运行期数据统一存放在本目录（E 盘）。

> **一份代码，两种使用模式（v0.1）**
> - **本地完整版**：你自己在本机运行（FastAPI + SQLite + React），支持 `/admin` 后台、DeepSeek AI 自动拆解公告、编辑与保存私密批注。
> - **静态只读分享版**：一键从本地 SQLite 导出**脱敏快照** `public_snapshot.json`，推送到 GitHub 后由 **GitHub Actions 自动构建并发布到 GitHub Pages**。**无需服务器、无需 Python 后端**，别人点链接即可筛选、搜索与查看（不含后台、API 密钥、草稿或私密批注）。

---

## 一、快速上手：先打开 PowerShell

如果你还不熟悉命令行，可以用下面任意一种方式打开 Windows **PowerShell**（复制命令后，在窗口内点**鼠标右键**或按 `Ctrl + V` 粘贴，再按 `Enter` 运行）：

- 按键盘 **`Win` 键** → 输入 **`powershell`** → 点击 **Windows PowerShell**（或 **终端**）。
- 或按 **`Win + X`** → 选择 **终端 / Windows PowerShell**。
- 或在 Antigravity / 编辑器内按 **``Ctrl + ` ``**，点右上角 **`+`** 可新建多个窗口。

> **为什么命令前都带 `-ExecutionPolicy Bypass -File`？**  
> Windows 默认禁止直接运行 `.ps1` 脚本文件。加上该参数仅对当前这一次命令临时放行，**不会**修改你的系统安全策略；另外所有前端脚本内部均显式调用 `npm.cmd`，避免被 `npm.ps1` 拦截。

---

## 二、日常操作指南

### 场景 A：本地启动完整版（日常自用 / 录入 / 调试）

打开**两个 PowerShell 窗口**，分别运行下面两条命令（**看网页期间两个窗口不要关闭**，最小化即可）：

```powershell
# 窗口 1：启动后端（FastAPI，8000 端口）
# 看到 "Uvicorn running on http://127.0.0.1:8000" 即成功
powershell -ExecutionPolicy Bypass -File 'E:\三角洲行动预测开发\scripts\start_backend.ps1'
```

```powershell
# 窗口 2：启动前端（Vite，5173 端口）
# 看到 "Local: http://127.0.0.1:5173/" 即成功
powershell -ExecutionPolicy Bypass -File 'E:\三角洲行动预测开发\scripts\start_frontend.ps1'
```

启动后在浏览器访问：
- **前台改动情报页**：`http://127.0.0.1:5173/`
- **版本档案页**：`http://127.0.0.1:5173/patches`
- **后台管理台**：`http://127.0.0.1:5173/admin`（默认口令见 `src/backend/.env` 的 `ADMIN_TOKEN`，初始为 `deltabrief-dev`）
- **FastAPI 自动接口文档（Swagger）**：`http://127.0.0.1:8000/docs`

**停止服务**：切回对应 PowerShell 窗口，按 **`Ctrl + C`**（或直接点窗口右上角 `×`）。

---

### 场景 B：配置 DeepSeek API 并录入新公告

1. 打开 `src/backend/.env`（若不存在，先复制 `src/backend/.env.example` 并改名为 `.env`）。
2. 将 `LLM_API_KEY=replace_with_your_deepseek_api_key` 替换为你的真实 DeepSeek API Key；如需修改后台口令，顺手改掉 `ADMIN_TOKEN`。
   - *若想切换阿里云百炼（通义千问）等其他 OpenAI 兼容平台，按 `.env.example` 中的注释修改 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL` 三行即可，无需改代码。*
3. **重启后端窗口**（`Ctrl + C` 后重新运行 `start_backend.ps1`）使新配置生效。
4. 打开 `http://127.0.0.1:5173/admin` 解锁：
   - 点 **「新建公告」** → 填标题、日期、更新类型、**版本阶段**（`下版本预告` / `当前版本` / `历史归档` — 首页仅显示前两者，且每次只看单篇，不混杂）、**具体公告详情页直达链接**（勿只填官网首页）。
     - 若填入 **Steam 官方中文同步公告链接**（如 `https://store.steampowered.com/news/app/2507950/view/...`），可直接点 **「一键拉取原文」** 自动抓取完整正文并保留 `#/##/###` 标题层级与 `●/○/■` 列表。
     - 若为国服官网 `df.qq.com`（JS 动态渲染），在浏览器打开后 `Ctrl+A` 复制正文粘贴即可。
   - 点 **「AI 自动拆解（保留已核对）」** → 后端 `parser v2.0` 会自动按标题树切分成小单元并发调用 LLM（**同时收录新增干员/武器/弹药/地图/玩法等 `content` 内容**，默认仅隐藏 `event` 福利活动/外观噪音），并自动执行 **漏项审计 + 最多 1 轮定向补抽**。
   - 点开下方 **「原文覆盖率与漏项审计 → 展开三色对照」**：绿 = 已抽取、灰 = 已忽略、红 = 未覆盖、黄 = 原文型号/实体未出现在生成条目中。只需重点处理标红/标黄行（支持单行 **「补抽」** 或 **「+ 转手动」**），无需肉眼通读上万字全文。
   - 逐条核对：修正倾向（新增/加强/削弱/平调等）、模式、隐藏不需要的噪音；填写 **研究批注** 时可逐条点击 **「对外公开 / 仅自己可见」**（默认私密）。
   - 点 **「确认并发布」** → 前台页面立即生效。*(当新赛季上线时，记得把旧赛季公告的「版本阶段」改为「历史归档」，它会自动退出首页、保留在 `/patches` 版本档案中。)*
   - *注：即使不填 API Key，也可以随时用 **「手动新增条目」** 正常录入。*

---

### 场景 C：发布「纯静态只读分享版」到 GitHub Pages（0 服务器）

本项目已内置自动化工作流 `.github/workflows/deploy-pages.yml`，**只需在 GitHub 上开启一次，以后每次推送自动上线**。

#### 首次上线（只需做 1 次）
1. 在 GitHub 上新建一个 **Public（公开）** 仓库（例如命名为 `deltabrief`；**不要**勾选初始化 README / .gitignore）。
   - *注：GitHub 免费账号的 Pages 要求仓库为 Public。`.gitignore` 已严格屏蔽 `.env`、本地数据库 `deltabrief.db`、`.venv`、`.cache` 与 `src/frontend/.npmrc`，公开仓库仅含代码、文档与脱敏快照。*
2. 在 PowerShell 中关联远程仓库并推送：
   ```powershell
   Set-Location 'E:\三角洲行动预测开发'
   git remote add origin https://github.com/<你的GitHub用户名>/deltabrief.git
   git push -u origin main
   ```
3. 打开你的 GitHub 仓库页面 → **Settings** → 左侧 **Pages** → **Build and deployment / Source** 选择 **「GitHub Actions」**。
4. 切到 **Actions** 标签页，等待约 1 分钟显示绿色对勾后，访问：
   `https://<你的GitHub用户名>.github.io/deltabrief/`

#### 以后每次录完新公告后如何更新线上网页？（2 步）
```powershell
# 第 1 步：从本地 SQLite 导出最新脱敏快照到 src/frontend/public/data/public_snapshot.json
& 'E:\三角洲行动预测开发\src\backend\.venv\python.exe' 'E:\三角洲行动预测开发\scripts\export_static.py'

# 第 2 步：提交并推送，GitHub Actions 会自动重新构建并发布
Set-Location 'E:\三角洲行动预测开发'
git add src/frontend/public/data/public_snapshot.json
git commit -m "chore: update public snapshot"
git push
```

#### 本地先预览静态版（可选，无需启动 Python 后端）
```powershell
# 一键导出 + 本地构建 dist/
powershell -ExecutionPolicy Bypass -File 'E:\三角洲行动预测开发\scripts\build_static.ps1'

# 在 http://127.0.0.1:4173/ 无后端预览
powershell -ExecutionPolicy Bypass -File 'E:\三角洲行动预测开发\scripts\preview_static.ps1'
```

*(备选：若未来需要脱离 GitHub 或用私有仓库免费托管，也可把 `build_static.ps1` 生成的 `src/frontend/dist/` 文件夹直接拖到 Cloudflare Pages Direct Upload。)*

> **安全提醒**：**绝对不要**把 `data/db/deltabrief.db` 或 `src/backend/.env` 提交到 Git 或发给别人；只提交和发布脱敏后的 `public_snapshot.json` / `dist/`。

---

### 场景 D：其他常用维护命令

```powershell
# 运行后端全部自动化测试（不污染本地 deltabrief.db，使用内存 SQLite）
Set-Location 'E:\三角洲行动预测开发\src\backend'
.\.venv\python.exe -m pytest -v

# 灌入幂等示例种子数据（重复运行不会产生重复记录）
Set-Location 'E:\三角洲行动预测开发\src\backend'
.\.venv\python.exe seed.py

# 仅导出脱敏 JSON 快照（不重新构建前端）
& 'E:\三角洲行动预测开发\src\backend\.venv\python.exe' 'E:\三角洲行动预测开发\scripts\export_static.py'

# 安装新的 Python 包（下载缓存指向 E 盘，不占 C 盘）
$env:PIP_CACHE_DIR = 'E:\三角洲行动预测开发\.cache\pip'
& 'E:\三角洲行动预测开发\src\backend\.venv\python.exe' -m pip install <包名>
```

---

## 三、目录分类说明

```text
三角洲行动预测开发/
├── README.md                              # 本操作说明
├── .github/workflows/deploy-pages.yml     # GitHub Pages 推送自动构建与发布流
├── .gitignore                             # 忽略 .env 密钥、.venv、node_modules、dist、.cache、本地 .db
├── docs/                                  # 需求、设计、调研与决策文档
│   ├── prd/v0.1_prd.md                    # v0.1 产品需求文档
│   ├── design/patch_analysis_and_schema.md# 公告样本调研与 v0.1–v1.0 演进式表结构
│   ├── design/parser_v2_recall_design.md  # parser v2.0 高召回率抽取与漏项审计设计
│   ├── research/api_and_deployment.md     # 2026 大模型 API 与部署方案调研
│   └── decisions/                         # 关键决策记录（ADR-001 / ADR-002）
├── data/                                  # 原始资料与运行期数据（全部留在 E 盘）
│   ├── raw/{patches,wiki,creators}/       # 原始公告原文 / Wiki 数值(v0.2) / 博主字幕(v0.3)
│   ├── processed/                         # 清洗后数据与黑话词典
│   ├── db/deltabrief.db                   # 本地 SQLite 主数据库（不上传 Git，定期复制备份即可）
│   ├── vectors/                           # 本地向量库索引（v0.4 启用，不上传 Git）
│   └── eval/                              # 评测集与版本复盘数据（v1.0 启用）
├── src/                                   # 正式项目源码
│   ├── backend/                           # Python 3.12 + FastAPI + SQLAlchemy（.venv 建在此处）
│   └── frontend/                          # React + TypeScript + Vite + Tailwind CSS v4
│       ├── .env.static                    # 静态构建配置（VITE_DATA_MODE=static，无敏感信息）
│       ├── public/data/public_snapshot.json # 脱敏公开快照（由 export_static.py 生成）
│       └── dist/                          # 构建产物（由 build_static.ps1 生成）
├── scripts/                               # 常用脚本
│   ├── start_backend.ps1                  # 启动本地 FastAPI 后端
│   ├── start_frontend.ps1                 # 启动本地 Vite 前端
│   ├── export_static.py                   # 从 SQLite 导出脱敏公开 JSON
│   ├── build_static.ps1                   # 一键导出 + 构建静态只读站
│   └── preview_static.ps1                 # 本地无后端预览静态只读站
├── assets/                                # Logo、截图、架构图
├── .cache/                                # pip / npm / conda 下载缓存（留在 E 盘，不上传 Git）
└── scratch/                               # 临时草稿与实验文件（不上传 Git）
```

---

## 四、当前阶段与演进路线

- **当前状态**：`v0.1` 本地全栈 + 静态只读导出模式已完成。
- **核心路线**：
  1. `v0.1` 结构化更新公告站（AI 辅助拆解后台 + 静态只读导出）✅ 已完成
  2. `v0.2` 实体档案、改动时间轴、基础数值表与黑话词典
  3. `v0.3` 博主预测观点聚合与共识看板（附原视频链接）
  4. `v0.4` AI 更新影响预测工作台（BM25 + 向量混合检索 + Rerank + Tool Calling + 推理模型）
  5. `v1.0` 版本上线复盘与评测闭环

---

## 五、常见问题（FAQ）

1. **提示“无法加载文件，因为在此系统上禁止运行脚本”怎么办？**  
   请按本文命令在前面加上 `powershell -ExecutionPolicy Bypass -File`；如需在终端直接调 `npm`，请改敲 `npm.cmd`。
2. **改了 `src/backend/.env` 里的 API Key 或口令没生效？**  
   环境变量只在后端启动时读取一次，请到后端 PowerShell 窗口按 `Ctrl + C` 停止，再重新运行 `start_backend.ps1`。
3. **怎么备份我的全部录入数据？**  
   先把后端停掉，直接把 `E:\三角洲行动预测开发\data\db\deltabrief.db` 复制一份存到别处或网盘即可。
4. **如果在公网通过内网穿透临时分享“本地完整版”，需要注意什么？**  
   一定要先把 `src/backend/.env` 里的 `ADMIN_TOKEN` 改成强口令并重启后端，否则拿到链接的人可以进入 `/admin`。
