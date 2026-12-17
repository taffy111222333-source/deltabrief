import { useState } from 'react'
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronUp, Loader2, Plus, Sparkles } from 'lucide-react'
import type { AuditBlock, AuditReport } from '../types'

interface Props {
  audit: AuditReport | null
  retryingBlockId: string | null
  onRetryBlock: (blockId: string) => Promise<void>
  onCreateFromBlock: (block: AuditBlock) => Promise<void>
}

export function CoveragePanel({ audit, retryingBlockId, onRetryBlock, onCreateFromBlock }: Props) {
  const [expanded, setExpanded] = useState(false)
  const [filter, setFilter] = useState<'issues' | 'covered' | 'ignored' | 'all'>('issues')

  if (!audit) return null

  const pct = (audit.coverage_ratio * 100).toFixed(1)
  const denom = Math.max(1, audit.substantive_blocks)
  const coveredPct = (audit.covered_count / denom) * 100
  const ignoredPct = (audit.ignored_count / denom) * 100
  const missingPct = (audit.missing_count / denom) * 100
  const issueCount = audit.missing_count + audit.warning_count

  const visibleBlocks = audit.blocks.filter((b) => {
    if (filter === 'issues') return b.status === 'missing' || b.warnings.length > 0
    if (filter === 'covered') return b.status === 'covered'
    if (filter === 'ignored') return b.status === 'ignored'
    return true
  })

  return (
    <div className="rounded-2xl border border-[#222D3A] bg-[#111820] overflow-hidden">
      <div className="p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-xs font-semibold text-[#E6EDF3]">原文覆盖率与漏项审计</span>
            <span
              className={`rounded-md border px-2 py-0.5 font-mono text-xs font-semibold ${
                issueCount === 0
                  ? 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300'
                  : 'border-amber-500/35 bg-amber-500/15 text-amber-300'
              }`}
            >
              {pct}%
            </span>
            <span className="font-mono text-[11px] text-[#7D8E9F]">
              共 {audit.substantive_blocks} 有效行（总 {audit.total_blocks} 行）
            </span>
          </div>

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-1 rounded-lg border border-[#253140] bg-[#0B1016] px-2.5 py-1 text-xs text-[#C9D3DE] hover:border-[#324254] cursor-pointer"
          >
            <span>{expanded ? '收起三色对照' : '展开三色对照'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>

        {/* 三色覆盖率进度条 */}
        <div className="flex h-2 w-full overflow-hidden rounded-full bg-[#1C2530]">
          {coveredPct > 0 && <div style={{ width: `${coveredPct}%` }} className="bg-emerald-500" title="已抽取" />}
          {ignoredPct > 0 && <div style={{ width: `${ignoredPct}%` }} className="bg-slate-500" title="已忽略噪音" />}
          {missingPct > 0 && <div style={{ width: `${missingPct}%` }} className="bg-red-500/85" title="未覆盖/疑似漏项" />}
        </div>

        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] font-mono">
          <span className="text-emerald-400">● 已抽取 {audit.covered_count} 行</span>
          <span className="text-slate-400">● 已忽略 {audit.ignored_count} 行</span>
          <span className={audit.missing_count > 0 ? 'text-red-400 font-semibold' : 'text-[#6F8296]'}>
            ● 未覆盖 {audit.missing_count} 行
          </span>
          <span className={audit.warning_count > 0 ? 'text-amber-400 font-semibold' : 'text-[#6F8296]'}>
            ▲ 型号/实体告警 {audit.warning_count} 条
          </span>
        </div>
      </div>

      {expanded && (
        <div className="border-t border-[#1D2631] bg-[#0B1016] p-4 space-y-3">
          {audit.entity_warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 space-y-1.5 text-xs">
              <div className="flex items-center gap-1.5 font-medium text-amber-300">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span>型号/实体一致性告警（已覆盖但生成条目中未出现以下代号）</span>
              </div>
              <ul className="space-y-1 pl-5 text-[11px] text-amber-100/90 list-disc">
                {audit.entity_warnings.map((w) => (
                  <li key={w.block_id} className="flex flex-wrap items-center justify-between gap-2">
                    <span>
                      <code className="mr-1.5 text-amber-300">{w.block_id}</code>
                      {w.reason}
                    </span>
                    <button
                      type="button"
                      disabled={retryingBlockId !== null}
                      onClick={() => onRetryBlock(w.block_id)}
                      className="rounded border border-amber-400/40 bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-200 hover:bg-amber-500/25 cursor-pointer"
                    >
                      补抽
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            {(
              [
                ['issues', `仅看问题 (${issueCount})`],
                ['covered', `已抽取 (${audit.covered_count})`],
                ['ignored', `已忽略 (${audit.ignored_count})`],
                ['all', `全部原文 (${audit.total_blocks})`],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                onClick={() => setFilter(k)}
                className={`rounded-lg border px-2.5 py-1 cursor-pointer ${
                  filter === k
                    ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                    : 'border-[#222D3A] bg-[#111820] text-[#8B949E] hover:text-[#E6EDF3]'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {visibleBlocks.length === 0 ? (
            <div className="flex items-center justify-center gap-2 rounded-xl border border-dashed border-[#222D3A] py-8 text-xs text-emerald-300">
              <CheckCircle2 className="h-4 w-4" />
              <span>当前筛选下没有未覆盖或告警行！</span>
            </div>
          ) : (
            <div className="max-h-96 overflow-y-auto space-y-1 pr-1 font-mono text-[11px]">
              {visibleBlocks.map((b) => {
                const isHeading = b.status === 'heading'
                const isMeta = b.status === 'image' || b.status === 'boilerplate'
                const borderCls =
                  b.status === 'missing'
                    ? 'border-l-red-500 bg-red-500/5'
                    : b.warnings.length > 0
                      ? 'border-l-amber-500 bg-amber-500/5'
                      : b.status === 'covered'
                        ? 'border-l-emerald-500/70 bg-emerald-500/5'
                        : b.status === 'ignored'
                          ? 'border-l-slate-500/60 bg-slate-500/5 opacity-75'
                          : 'border-l-[#253140] bg-transparent opacity-60'

                return (
                  <div
                    key={b.id}
                    className={`flex flex-wrap items-start justify-between gap-2 rounded-r-lg border border-l-2 border-[#1B2430] px-2.5 py-1.5 ${borderCls}`}
                  >
                    <div className="min-w-0 flex-1 space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="shrink-0 text-[#6F8296]">{b.id}</span>
                        {b.heading_path.length > 0 && filter === 'issues' && (
                          <span className="text-[10px] text-[#5C6E82] truncate max-w-xs">
                            {b.heading_path.join(' > ')}
                          </span>
                        )}
                        <span
                          className={
                            isHeading
                              ? 'font-sans font-semibold text-sky-300'
                              : isMeta
                                ? 'text-[#6F8296]'
                                : 'font-sans text-[#D4DCE5] break-words'
                          }
                        >
                          {b.text}
                        </span>
                      </div>
                      {b.reason && b.status === 'ignored' && (
                        <p className="pl-10 font-sans text-[10px] text-slate-400">忽略原因：{b.reason}</p>
                      )}
                      {b.warnings.map((w, i) => (
                        <p key={i} className="pl-10 font-sans text-[10px] text-amber-300">
                          ▲ {w}
                        </p>
                      ))}
                    </div>

                    <div className="flex shrink-0 items-center gap-1.5 font-sans">
                      {b.status === 'covered' && (
                        <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] text-emerald-300">
                          已抽取
                        </span>
                      )}
                      {b.status === 'ignored' && (
                        <span className="rounded bg-slate-600/25 px-1.5 py-0.5 text-[10px] text-slate-300">
                          已忽略
                        </span>
                      )}
                      {b.status === 'missing' && (
                        <>
                          <button
                            type="button"
                            onClick={() => onCreateFromBlock(b)}
                            className="inline-flex items-center gap-0.5 rounded border border-[#2C3A4B] bg-[#131A22] px-1.5 py-0.5 text-[10px] text-[#C9D3DE] hover:text-white cursor-pointer"
                          >
                            <Plus className="h-2.5 w-2.5" />
                            转手动
                          </button>
                          <button
                            type="button"
                            disabled={retryingBlockId !== null}
                            onClick={() => onRetryBlock(b.id)}
                            className="inline-flex items-center gap-0.5 rounded border border-sky-500/40 bg-sky-500/15 px-1.5 py-0.5 text-[10px] text-sky-200 hover:bg-sky-500/25 disabled:opacity-50 cursor-pointer"
                          >
                            {retryingBlockId === b.id ? (
                              <Loader2 className="h-2.5 w-2.5 animate-spin" />
                            ) : (
                              <Sparkles className="h-2.5 w-2.5" />
                            )}
                            补抽
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
