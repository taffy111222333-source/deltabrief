import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Calendar, ExternalLink, FileText, ListFilter } from 'lucide-react'
import { api } from '../api'
import { ChangeCard } from '../components/ChangeCard'
import { DirectionBar } from '../components/DirectionBar'
import {
  DIRECTION_OPTIONS,
  MODE_OPTIONS,
  PATCH_TYPE_LABEL,
  PUBLIC_CATEGORY_OPTIONS,
  RELEASE_STAGE_META,
  formatSeasonTag,
} from '../constants'
import type { CategoryType, ChangeItemPublic, DirectionType, ModeType, PatchDetail } from '../types'

export function PatchDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [patch, setPatch] = useState<PatchDetail | null>(null)
  const [changes, setChanges] = useState<ChangeItemPublic[]>([])
  const [tab, setTab] = useState<'items' | 'raw'>('items')
  const [mode, setMode] = useState<ModeType>('all')
  const [category, setCategory] = useState<CategoryType | ''>('')
  const [direction, setDirection] = useState<DirectionType | ''>('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    setLoading(true)
    setError(null)
    api
      .getPatch(id)
      .then(setPatch)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false))
  }, [id])

  useEffect(() => {
    if (!id) return
    api
      .listChanges({ patch_id: id, mode, category, direction, page_size: 100 })
      .then((res) => setChanges(res.items))
      .catch(() => {})
  }, [id, mode, category, direction])

  if (loading) {
    return <div className="h-48 animate-pulse rounded-2xl border border-[#1E2834] bg-[#131A22]/70" />
  }
  if (error || !patch) {
    return (
      <div className="space-y-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-6 text-sm text-red-200">
        <p>{error || '公告不存在'}</p>
        <Link to="/patches" className="inline-flex items-center gap-1 text-xs text-emerald-300 underline">
          返回版本档案
        </Link>
      </div>
    )
  }

  const seasonTag = formatSeasonTag(patch.season_code, patch.season_name)

  return (
    <div className="space-y-5">
      <Link
        to="/patches"
        className="inline-flex items-center gap-1 text-xs text-[#8B949E] hover:text-[#E6EDF3] transition-colors"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        返回版本档案
      </Link>

      <section className="rounded-2xl border border-[#222D3A] bg-[#131A22]/90 p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 font-mono text-[#9FB0C2]">
              <Calendar className="h-3.5 w-3.5 text-[#6F8296]" />
              {patch.patch_date}
            </span>
            <span
              className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${RELEASE_STAGE_META[patch.release_stage].badgeClass}`}
            >
              {RELEASE_STAGE_META[patch.release_stage].label}
            </span>
            {seasonTag && (
              <span className="rounded-md border border-[#253140] bg-[#0E141B] px-2 py-0.5 text-[#C9D3DE]">
                {seasonTag}
              </span>
            )}
            <span className="rounded-md border border-sky-500/25 bg-sky-500/10 px-2 py-0.5 text-sky-300">
              {PATCH_TYPE_LABEL[patch.patch_type]}
            </span>
          </div>
          {patch.source_url && (
            <a
              href={patch.source_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-lg border border-[#253140] bg-[#0E141B] px-2.5 py-1 text-sky-400 hover:text-sky-300"
            >
              跳转官方原文
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
        </div>

        <div>
          <h1 className="text-lg sm:text-xl font-semibold text-[#E6EDF3]">{patch.title}</h1>
          {patch.summary && (
            <p className="mt-2 text-sm leading-relaxed text-[#9FB0C2]">{patch.summary}</p>
          )}
        </div>

        <DirectionBar counts={patch.counts} />
      </section>

      {/* Tab 切换 */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1D2631] pb-3">
        <div className="inline-flex gap-1 rounded-xl border border-[#1E2834] bg-[#0B1016] p-1">
          <button
            type="button"
            onClick={() => setTab('items')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium cursor-pointer ${
              tab === 'items' ? 'bg-[#1A2430] text-[#E6EDF3]' : 'text-[#8B949E] hover:text-[#E6EDF3]'
            }`}
          >
            <ListFilter className="h-3.5 w-3.5" />
            结构化改动 ({patch.counts.total})
          </button>
          <button
            type="button"
            onClick={() => setTab('raw')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium cursor-pointer ${
              tab === 'raw' ? 'bg-[#1A2430] text-[#E6EDF3]' : 'text-[#8B949E] hover:text-[#E6EDF3]'
            }`}
          >
            <FileText className="h-3.5 w-3.5" />
            完整官方原文
          </button>
        </div>

        {tab === 'items' && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as ModeType)}
              className="rounded-lg border border-[#222D3A] bg-[#0E141B] px-2.5 py-1.5 text-xs text-[#E6EDF3]"
            >
              {MODE_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.value === 'all' ? '全部模式' : o.label}
                </option>
              ))}
            </select>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value as CategoryType | '')}
              className="rounded-lg border border-[#222D3A] bg-[#0E141B] px-2.5 py-1.5 text-xs text-[#E6EDF3]"
            >
              <option value="">全部性质</option>
              {PUBLIC_CATEGORY_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
            <select
              value={direction}
              onChange={(e) => setDirection(e.target.value as DirectionType | '')}
              className="rounded-lg border border-[#222D3A] bg-[#0E141B] px-2.5 py-1.5 text-xs text-[#E6EDF3]"
            >
              <option value="">全部倾向</option>
              {DIRECTION_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {tab === 'items' ? (
        changes.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[#263241] p-10 text-center text-xs text-[#8B949E]">
            当前筛选下无改动条目。
          </div>
        ) : (
          <div className="space-y-3">
            {changes.map((item) => (
              <ChangeCard key={item.id} item={item} showPatchLink={false} />
            ))}
          </div>
        )
      ) : (
        <pre className="whitespace-pre-wrap break-words rounded-2xl border border-[#222D3A] bg-[#0E141B] p-5 text-xs sm:text-sm leading-7 text-[#C9D3DE] font-sans">
          {patch.raw_content}
        </pre>
      )}
    </div>
  )
}
