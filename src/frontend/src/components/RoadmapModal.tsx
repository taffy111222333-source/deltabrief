import { X, CheckCircle2, Circle } from 'lucide-react'

const MILESTONES = [
  {
    version: 'v0.1',
    title: '结构化更新公告站（当前）',
    active: true,
    desc: '官方公告 AI 自动拆解为原子改动卡片，支持模式隔离（优先烽火地带）、跨实体联动搜索、原文溯源与逐条批注公开控制。',
    tech: 'FastAPI · SQLAlchemy · SQLite · React · Tailwind · DeepSeek API',
  },
  {
    version: 'v0.2',
    title: '实体档案与改动时间轴',
    active: false,
    desc: '为每把武器、配件、干员、收集品建立独立档案与跨版本加强/削弱曲线；接入基础数值表与游戏黑话术语词典。',
    tech: '标准实体表 · 多对多关联 · 同义词映射',
  },
  {
    version: 'v0.3',
    title: '博主预测聚合与共识看板',
    active: false,
    desc: '半自动采集测试博主视频字幕与观点，直接挂载到对应版本与单条改动下，展示看涨/看跌共识度与原视频链接。',
    tech: '字幕提取 / ASR · LLM 观点抽取 · HITL 审核流',
  },
  {
    version: 'v0.4',
    title: 'AI 更新影响预测工作台',
    active: false,
    desc: '图形化点选假设改动（如配件 +2 操速）或用黑话提问，结合精确数值计算与历史/博主证据链生成结构化预测报告。',
    tech: 'BM25 + 向量混合检索 · Rerank · Tool Calling · 推理模型',
  },
  {
    version: 'v1.0',
    title: '预测复盘与评测闭环',
    active: false,
    desc: '版本上线后录入实际环境与梯队变化，回测 AI 与各博主的预测准确率，沉淀消融实验数据；按需打包桌面端。',
    tech: 'LLM Eval 评测集 · 命中率统计 · Tauri（可选）',
  },
]

export function RoadmapModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-[#253140] bg-[#111820] p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold text-[#E6EDF3]">DeltaBrief 演进路线图</h2>
            <p className="mt-1 text-xs text-[#8B949E]">
              《三角洲行动》更新情报与影响预测平台 · 长期小步迭代（v0.1 → v1.0）
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-[#8B949E] hover:bg-[#1C2530] hover:text-[#E6EDF3] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <ol className="mt-5 space-y-3">
          {MILESTONES.map((m) => (
            <li
              key={m.version}
              className={`rounded-xl border p-4 ${
                m.active
                  ? 'border-emerald-500/40 bg-emerald-500/5'
                  : 'border-[#1F2A36] bg-[#0D131A]'
              }`}
            >
              <div className="flex items-center gap-2">
                {m.active ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : (
                  <Circle className="h-4 w-4 text-[#4B5B6E]" />
                )}
                <span className="font-mono text-xs font-semibold text-emerald-300">{m.version}</span>
                <span className="text-sm font-medium text-[#E6EDF3]">{m.title}</span>
              </div>
              <p className="mt-1.5 pl-6 text-xs leading-relaxed text-[#9FB0C2]">{m.desc}</p>
              <p className="mt-1.5 pl-6 font-mono text-[11px] text-[#6F8296]">{m.tech}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}
