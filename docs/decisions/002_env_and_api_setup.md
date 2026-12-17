# ADR-002：开发环境与默认 API 选型确认

- **日期**：2026-12-17
- **状态**：已确认并完成本地安装

## 选型结论

| 决策项 | 结论 | 说明 |
| :--- | :--- | :--- |
| 本地数据库 | **SQLAlchemy + SQLite** | 零后台服务、零常驻内存，数据文件位于 `data/db/deltabrief.db`。通过 `DATABASE_URL` 环境变量抽象，后续上云可无痛切换 PostgreSQL（或本地 MySQL）。 |
| 默认运行时 LLM API | **DeepSeek API** | 通过 `openai` 兼容 SDK 调用，配置见 `src/backend/.env.example`（需复制为 `.env` 后填入真实 Key）。后续换其他平台只需改 3 行 `.env`。 |
| 开发期 AI 协作 | **Antigravity** | 个人会员额度用于开发、排错与架构讨论；后端程序运行时使用独立 API Key（官方订阅额度不直接提供外部 API Key）。 |
| 磁盘存放策略 | **全部落在 E 盘** | Python 虚拟环境、Node.js 本体、pip/npm/conda 缓存与项目数据均位于 E 盘，不额外占用 C 盘。 |

## 本地已就绪环境清单（已验证）

| 组件 | 版本 | 路径 / 位置 |
| :--- | :--- | :--- |
| Python（项目独立环境） | `3.12.16` | `E:\三角洲行动预测开发\src\backend\.venv`（由 Conda 创建，不改动 `base` 的 `3.14.6`） |
| SQLite（内置） | `3.55.0` | 随 Python 3.12.16 内置，已通过 SQLAlchemy `SELECT 1` 连通性验证 |
| 后端核心库 | `fastapi 0.168.1` · `uvicorn 0.58.0` · `sqlalchemy 2.1.10` · `pydantic 2.14.4` · `pydantic-settings 2.16.4` · `openai 2.54.0` · `httpx 0.29.0` · `pytest 9.2.0` | 见 `src/backend/requirements.txt` |
| Node.js / npm | `v26.15.0` / `11.21.3` | `E:\nodejs\`（已写入系统 `PATH`） |
| Git | `2.45.1` | `C:\Program Files\Git\cmd`（已在根目录初始化 `main` 分支，全局身份已就绪） |
| 缓存目录 | — | `E:\三角洲行动预测开发\.cache\{pip,npm,conda_pkgs}`（`src/frontend/.npmrc` 已自动指向 npm 缓存） |

## 常用激活与安装命令（备忘）

```powershell
# 1. 后续安装新的 Python 包（缓存走 E 盘）
$env:PIP_CACHE_DIR = 'E:\三角洲行动预测开发\.cache\pip'
& 'E:\三角洲行动预测开发\src\backend\.venv\python.exe' -m pip install <包名>

# 2. 如果在 Anaconda Prompt 中手动激活环境
conda activate E:\三角洲行动预测开发\src\backend\.venv

# 3. 准备后端环境变量（填入 DeepSeek API Key 与后台口令）
Copy-Item 'E:\三角洲行动预测开发\src\backend\.env.example' 'E:\三角洲行动预测开发\src\backend\.env'
```
