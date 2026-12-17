import { useState } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, ChevronUp, ExternalLink, Lightbulb, Link2, Quote, Sparkles, Target } from 'lucide-react'
import type { ChangeItemPublic } from '../types'
import {
  DIRECTION_META,
  PATCH_TYPE_LABEL,
  TARGET_TYPE_LABEL,
  formatDelta,
  formatModes,
  formatSeasonTag,
} from '../constants'

export function ChangeCard({
  item,
  showPatchLink = true,
}: {
  item: ChangeItemPublic
  showPatchLink?: boolean
}) {
  const [expanded, setExpanded] = useState(false)
  const meta = DIRECTION_META[item.direction]
  const deltaText = formatDelta(item.delta_num, item.unit)
  const seasonTag = formatSeasonTag(item.patch.season_code, item.patch.season_name)

  const hasDiff = Boolean(item.value_before || item.value_after)

  return (
    <article
      className="group rounded-xl border border-[#222D3A] bg-[#131A22]/90 transition-colors hover:border-[#324254]"
    >
      <div className="p-4 sm:p-5">
        {/* 第一行：倾向 + 对象名 + 标签 */}
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 min-w-0">
            <span
              className={`inline-flex shrink-0 items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium ${meta.badgeClass}`}
            >
              <span>{meta.arrow}</span>
              <span>{meta.label}</span>
            </span>

            <h3 className="text-[15px] font-semibold tracking-tight text-[#E6EDF3]">
              {item.parent_name && (
                <span className="text-[#8B949E] font-normal">
                  {item.parent_name}
                  <span className="mx-1.5 text-[#3B4A5C]">·</span>
                </span>
              )}
              <span>{item.target_name}</span>
            </h3>

            {item.category === 'content' && (
              <span className="inline-flex items-center gap-1 rounded-md border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-[11px] font-medium text-sky-300">
                <Sparkles className="h-3 w-3" />
                新增内容
              </span>
            )}

            {item.impact_level === 'high' && (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 text-[11px] text-emerald-300/90">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                重点
              </span>
            )}

            {item.related_names.map((name) => (
              <span
                key={name}
                className="inline-flex items-center gap-1 rounded-md border border-sky-500/25 bg-sky-500/10 px-1.5 py-0.5 text-[11px] text-sky-300"
              >
                <Link2 className="h-3 w-3" />
                联动: {name}
              </span>
            ))}
          </div>

          <div className="flex shrink-0 items-center gap-1.5 text-[11px]">
            <span className="rounded-md border border-[#253140] bg-[#0E141B] px-2 py-0.5 text-[#9FB0C2]">
              {TARGET_TYPE_LABEL[item.target_type]}
            </span>
            <span className="rounded-md border border-[#253140] bg-[#0E141B] px-2 py-0.5 text-[#9FB0C2]">
              {formatModes(item.modes)}
            </span>
          </div>
        </div>

        {/* 第二行：人话摘要 */}
        <p className="mt-2.5 text-sm leading-relaxed text-[#C9D3DE]">{item.change_summary}</p>

        {/* 第三行：属性与数值 Diff（新增内容单独高亮呈现） */}
        {item.category === 'content' && !item.value_before ? (
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-sky-500/20 bg-sky-500/5 px-3 py-2 text-xs">
            <span className="font-medium text-sky-300">{item.attribute_raw}</span>
            {item.value_after && <span className="text-[#C9D3DE]">{item.value_after}</span>}
          </div>
        ) : (
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-[#1D2631] bg-[#0E141B]/90 px-3 py-2 text-xs">
            <span className="font-medium text-[#8B949E]">{item.attribute_raw}</span>
            {item.attribute_std && item.attribute_std !== item.attribute_raw && (
              <span className="rounded bg-[#1A2430] px-1.5 py-0.5 text-[10px] text-[#7D8E9F]">
                {item.attribute_std}
              </span>
            )}
            {hasDiff && (
              <div className="flex flex-wrap items-center gap-1.5 font-mono text-[13px] ml-1">
                {item.value_before && (
                  <span className="text-[#7D8E9F] line-through decoration-[#4B5B6E]">
                    {item.value_before}
                  </span>
                )}
                {item.value_before && item.value_after && <span className="text-[#4B5B6E]">→</span>}
                {item.value_after && (
                  <span className={`font-semibold ${meta.textClass}`}>
                    {item.value_after}
                    {item.unit && !item.value_after.includes(item.unit) ? ` ${item.unit}` : ''}
                  </span>
                )}
                {deltaText && (
                  <span className={`ml-1 rounded px-1.5 py-0.5 text-[11px] font-medium border ${meta.badgeClass}`}>
                    {deltaText}
                  </span>
                )}
              </div>
            )}
          </div>
        )}

        {/* 第四行：元信息 + 展开按钮 */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-[#7D8E9F]">
          <div className="flex flex-wrap items-center gap-2">
            {showPatchLink ? (
              <Link
                to={`/patches/${item.patch.id}`}
                className="font-mono hover:text-emerald-300 transition-colors"
              >
                {item.patch.patch_date}
                <span className="mx-1.5 text-[#3B4A5C]">·</span>
                {seasonTag ? `${seasonTag} ` : ''}
                {PATCH_TYPE_LABEL[item.patch.patch_type]}
              </Link>
            ) : (
              <span className="font-mono">{item.patch.patch_date}</span>
            )}

            {item.has_public_note && (
              <span className="inline-flex items-center gap-1 rounded bg-amber-500/10 px-1.5 py-0.5 text-[11px] text-amber-300">
                <Lightbulb className="h-3 w-3" />
                含批注
              </span>
            )}
            {item.dev_intent && (
              <span className="inline-flex items-center gap-1 rounded bg-violet-500/10 px-1.5 py-0.5 text-[11px] text-violet-300">
                <Target className="h-3 w-3" />
                含设计意图
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-[#9FB0C2] hover:bg-[#1B2430] hover:text-[#E6EDF3] transition-colors cursor-pointer"
          >
            <span>{expanded ? '收起详情' : '展开详情'}</span>
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* 展开区：原文摘录 + 设计意图 + 公开批注 */}
      {expanded && (
        <div className="space-y-3 border-t border-[#1D2631] bg-[#0D1218]/90 px-4 py-3.5 sm:px-5 rounded-b-xl text-xs">
          <div className="flex items-start gap-2 text-[#9FB0C2]">
            <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5C6E82]" />
            <div className="flex-1 leading-relaxed">
              <span className="text-[#6F8296] mr-1">原文摘录：</span>
              <span className="text-[#C9D3DE]">{item.raw_snippet}</span>
              {item.patch.source_url && (
                <a
                  href={item.patch.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="ml-2 inline-flex items-center gap-0.5 text-sky-400 hover:text-sky-300"
                >
                  官方来源
                  <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          </div>

          {item.dev_intent && (
            <div className="flex items-start gap-2 rounded-lg border border-violet-500/20 bg-violet-500/5 px-3 py-2 text-[#C9D3DE]">
              <Target className="mt-0.5 h-3.5 w-3.5 shrink-0 text-violet-400" />
              <div className="leading-relaxed">
                <span className="font-medium text-violet-300 mr-1.5">官方设计意图：</span>
                {item.dev_intent}
              </div>
            </div>
          )}

          {item.research_note && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-[#E6EDF3]">
              <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
              <div className="leading-relaxed whitespace-pre-wrap">
                <span className="font-medium text-amber-300 mr-1.5">研究批注：</span>
                {item.research_note}
              </div>
            </div>
          )}
        </div>
      )}
    </article>
  )
}
