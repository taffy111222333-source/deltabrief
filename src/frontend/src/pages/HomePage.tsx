import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Archive,
  ArrowRight,
  Clock,
  ExternalLink,
  Flame,
  RotateCcw,
  Search,
  Sparkles,
  X,
} from 'lucide-react'
import { IS_STATIC_MODE, api } from '../api'
import { ChangeCard } from '../components/ChangeCard'
import {
  DIRECTION_OPTIONS,
  MODE_OPTIONS,
  PATCH_TYPE_LABEL,
  PUBLIC_CATEGORY_OPTIONS,
  RELEASE_STAGE_META,
  TARGET_TYPE_OPTIONS,
  formatSeasonTag,
} from '../constants'
import type {
  CategoryType,
  ChangeItemPublic,
  DirectionType,
  ModeType,
  PatchListItem,
  TargetType,
} from '../types'

type HomeStage = 'current' | 'upcoming'
const PAGE_SIZE = 50

export function HomePage() {
  const [stage, setStage] = useState<HomeStage>('current')
  const [selectedPatchId, setSelectedPatchId] = useState<string>('')
  const [mode, setMode] = useState<ModeType>('hazard')
  const [category, setCategory] = useState<CategoryType | ''>('')
  const [targetType, setTargetType] = useState<TargetType | ''>('')
  const [direction, setDirection] = useState<DirectionType | ''>('')
  const [hasNote, setHasNote] = useState(false)
  const [searchInput, setSearchInput] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [page, setPage] = useState(1)

  const [patches, setPatches] = useState<PatchListItem[]>([])
  const [patchesLoading, setPatchesLoading] = useState(true)
  const [items, setItems] = useState<ChangeItemPublic[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // 搜索 250ms 防抖
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput)
      setPage(1)
    }, 250)
    return () => window.clearTimeout(timer)
  }, [searchInput])

  // 首页只拉取 upcoming 与 current 版本（更早的历史归档版本留在 /patches）
  useEffect(() => {
    let cancelled = false
    setPatchesLoading(true)
    api
      .listPatches({ mode, include_archive: false })
      .then((data) => {
        if (!cancelled) setPatches(data)
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setPatchesLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [mode])

  const upcomingPatches = useMemo(
    () => patches.filter((p) => p.release_stage === 'upcoming'),
    [patches],
  )
  const currentPatches = useMemo(
    () => patches.filter((p) => p.release_stage === 'current'),
    [patches],
  )
  const stagePatches = stage === 'upcoming' ? upcomingPatches : currentPatches

  // 切换阶段或首次加载时，自动锁定该阶段最新的一篇公告，绝不把多个版本混在一起
  useEffect(() => {
    if (stagePatches.length === 0) {
      if (selectedPatchId !== '') setSelectedPatchId('')
      return
    }
    if (!stagePatches.some((p) => p.id === selectedPatchId)) {
      setSelectedPatchId(stagePatches[0].id)
      setPage(1)
    }
  }, [stagePatches, selectedPatchId])

  const activePatch = useMemo(
    () => stagePatches.find((p) => p.id === selectedPatchId) ?? null,
    [stagePatches, selectedPatchId],
  )

  // 仅拉取当前选中单篇公告的改动条目
  useEffect(() => {
    if (!selectedPatchId) {
      setItems([])
      setTotal(0)
      setLoading(false)
      return
    }
    let cancelled = false
    setLoading(true)
    setError(null)
    api
      .listChanges({
        patch_id: selectedPatchId,
        mode,
        category,
        target_type: targetType,
        direction,
        q: debouncedQuery,
        has_note: hasNote,
        page,
        page_size: PAGE_SIZE,
      })
      .then((data) => {
        if (!cancelled) {
          setItems(data.items)
          setTotal(data.total)
        }
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [selectedPatchId, mode, category, targetType, direction, debouncedQuery, hasNote, page])

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const hasActiveFilter =
    mode !== 'hazard' ||
    Boolean(category) ||
    Boolean(targetType) ||
    Boolean(direction) ||
    hasNote ||
    Boolean(searchInput.trim())

  const resetFilters = () => {
    setMode('hazard')
    setCategory('')
    setTargetType('')
    setDirection('')
    setHasNote(false)
    setSearchInput('')
    setDebouncedQuery('')
    setPage(1)
  }

  const selectClass =
    'rounded-lg border border-[#222D3A] bg-[#0E141B] px-2.5 py-1.5 text-xs text-[#E6EDF3] outline-none transition-colors focus:border-emerald-500/60'

  return (
    <div className="space-y-5">
      {/* 一级切换：只展示「当前版本」与「下版本预告」两大板块 */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex flex-wrap gap-1.5 rounded-2xl border border-[#222D3A] bg-[#0E141B] p-1.5">
            <button
              type="button"
              onClick={() => {
                setStage('upcoming')
                setPage(1)
              }}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs sm:text-sm font-medium transition-colors cursor-pointer ${
                stage === 'upcoming'
                  ? 'border border-sky-500/40 bg-sky-500/15 text-sky-200'
                  : 'border border-transparent text-[#8B949E] hover:text-[#E6EDF3]'
              }`}
            >
              <Clock className="h-3.5 w-3.5 text-sky-400" />
              <span>下版本预告</span>
              <span className="rounded-full bg-[#19232F] px-2 py-0.5 font-mono text-[11px] text-[#9FB0C2]">
                {upcomingPatches.length}
              </span>
            </button>

            <button
              type="button"
              onClick={() => {
                setStage('current')
                setPage(1)
              }}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs sm:text-sm font-medium transition-colors cursor-pointer ${
                stage === 'current'
                  ? 'border border-emerald-500/40 bg-emerald-500/15 text-emerald-200'
                  : 'border border-transparent text-[#8B949E] hover:text-[#E6EDF3]'
              }`}
            >
              <Flame className="h-3.5 w-3.5 text-emerald-400" />
              <span>当前版本（对比上版本）</span>
              <span className="rounded-full bg-[#19232F] px-2 py-0.5 font-mono text-[11px] text-[#9FB0C2]">
                {currentPatches.length}
              </span>
            </button>
          </div>

          <Link
            to="/patches"
            className="inline-flex items-center gap-1.5 text-xs text-[#8B949E] hover:text-emerald-300 transition-colors"
          >
            <Archive className="h-3.5 w-3.5" />
            <span>查看更早历史版本档案</span>
            <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {/* 二级单选：当前阶段下包含多篇公告时，明确按单篇切换，绝不混在一起 */}
        {stagePatches.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-[#6F8296]">选择查看版本：</span>
            {stagePatches.map((p, idx) => {
              const active = p.id === selectedPatchId
              const season = formatSeasonTag(p.season_code, p.season_name)
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => {
                    setSelectedPatchId(p.id)
                    setPage(1)
                  }}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs transition-colors cursor-pointer ${
                    active
                      ? 'border-emerald-500/45 bg-[#162328] text-[#E6EDF3] font-medium'
                      : 'border-[#222D3A] bg-[#111820] text-[#8B949E] hover:border-[#324254] hover:text-[#C9D3DE]'
                  }`}
                >
                  <span className="font-mono text-[11px] text-[#9FB0C2]">{p.patch_date}</span>
                  <span>
                    {season ? `${season} ` : ''}
                    {PATCH_TYPE_LABEL[p.patch_type]}
                  </span>
                  {idx === 0 && (
                    <span className="rounded bg-emerald-500/15 px-1.5 py-0.2 text-[10px] text-emerald-300">
                      最新
                    </span>
                  )}
                  <span className="font-mono text-[10px] text-[#6F8296]">({p.counts.total})</span>
                </button>
              )
            })}
          </div>
        )}
      </section>

      {/* 空状态：例如当前尚未发布下版本官方预告 */}
      {!patchesLoading && stagePatches.length === 0 ? (
        <section className="rounded-2xl border border-dashed border-[#263241] bg-[#10161D]/70 px-6 py-16 text-center space-y-3">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-sky-500/30 bg-sky-500/10 text-sky-400">
            <Clock className="h-5 w-5" />
          </div>
          <h2 className="text-base font-semibold text-[#E6EDF3]">
            {stage === 'upcoming' ? '暂无已发布的下版本官方预告' : '暂无当前版本公告'}
          </h2>
          <p className="mx-auto max-w-md text-xs leading-relaxed text-[#8B949E]">
            {stage === 'upcoming'
              ? '为保证情报真实，这里仅展示官方已公布的下一期前瞻、体验服或即将实装的更新预告。待官方发布后，在管理台将「版本阶段」设为「下版本预告」并发布即可。'
              : '请在管理台录入公告并将「版本阶段」设为「当前版本」后发布。'}
          </p>
          <div className="flex items-center justify-center gap-3 pt-1">
            {stage === 'upcoming' && currentPatches.length > 0 && (
              <button
                type="button"
                onClick={() => setStage('current')}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-500 cursor-pointer"
              >
                切回当前版本
              </button>
            )}
            {!IS_STATIC_MODE && (
              <Link
                to="/admin"
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#2C3A4B] bg-[#131A22] px-4 py-2 text-xs text-[#C9D3DE] hover:text-[#E6EDF3]"
              >
                前往管理台录入
              </Link>
            )}
          </div>
        </section>
      ) : (
        <>
          {/* 当前选中版本的速览卡 */}
          {activePatch && (
            <section className="rounded-2xl border border-[#222D3A] bg-gradient-to-r from-[#121A23] via-[#121B22] to-[#101A1D] p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1.5 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-medium ${RELEASE_STAGE_META[activePatch.release_stage].badgeClass}`}
                    >
                      {RELEASE_STAGE_META[activePatch.release_stage].label}
                    </span>
                    <span className="font-mono text-[#8B949E]">{activePatch.patch_date}</span>
                    {formatSeasonTag(activePatch.season_code, activePatch.season_name) && (
                      <span className="rounded bg-[#1A2430] px-1.5 py-0.5 text-[#C9D3DE]">
                        {formatSeasonTag(activePatch.season_code, activePatch.season_name)}
                      </span>
                    )}
                    <span className="text-[#6F8296]">{PATCH_TYPE_LABEL[activePatch.patch_type]}</span>
                  </div>

                  <h1 className="text-base sm:text-lg font-semibold text-[#E6EDF3]">
                    {activePatch.title}
                  </h1>
                  {activePatch.summary && (
                    <p className="text-xs sm:text-sm leading-relaxed text-[#9FB0C2]">
                      {activePatch.summary}
                    </p>
                  )}
                </div>

                <div className="flex flex-row sm:flex-col items-center sm:items-end justify-between gap-2.5 w-full sm:w-auto shrink-0">
                  <div className="flex flex-wrap items-center gap-1.5 font-mono text-xs">
                    {activePatch.counts.new > 0 && (
                      <span className="inline-flex items-center gap-1 rounded-md border border-sky-500/30 bg-sky-500/10 px-2 py-1 text-sky-300">
                        <Sparkles className="h-3 w-3" />
                        新增 {activePatch.counts.new}
                      </span>
                    )}
                    {activePatch.counts.buff > 0 && (
                      <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-1 text-emerald-300">
                        ↑ 加强 {activePatch.counts.buff}
                      </span>
                    )}
                    {activePatch.counts.nerf > 0 && (
                      <span className="rounded-md border border-red-500/30 bg-red-500/10 px-2 py-1 text-red-300">
                        ↓ 削弱 {activePatch.counts.nerf}
                      </span>
                    )}
                    {activePatch.counts.adjust + activePatch.counts.rework > 0 && (
                      <span className="hidden sm:inline-flex rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-amber-300">
                        ↔ 调整 {activePatch.counts.adjust + activePatch.counts.rework}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-xs">
                    {activePatch.source_url && (
                      <a
                        href={activePatch.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-sky-400 hover:text-sky-300 transition-colors"
                      >
                        官方公告原文
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                    <Link
                      to={`/patches/${activePatch.id}`}
                      className="inline-flex items-center gap-1 font-medium text-emerald-400 hover:text-emerald-300 transition-colors"
                    >
                      版本详情与归档
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              </div>
            </section>
          )}

          {/* 筛选栏（严格作用于当前选中的这一篇公告） */}
          <section className="space-y-3 rounded-2xl border border-[#222D3A] bg-[#111820]/90 p-4">
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <div className="inline-flex flex-wrap rounded-xl border border-[#1E2834] bg-[#0B1016] p-1 gap-1">
                {MODE_OPTIONS.map((opt) => {
                  const active = mode === opt.value
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      onClick={() => {
                        setMode(opt.value)
                        setPage(1)
                      }}
                      className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer ${
                        active
                          ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/35'
                          : 'text-[#8B949E] hover:text-[#E6EDF3] border border-transparent'
                      }`}
                    >
                      {opt.label}
                    </button>
                  )
                })}
              </div>

              <div className="relative w-full md:w-80">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#6F8296]" />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="搜干员 / 枪械 / 配件 / 收集品 / 联动…"
                  className="w-full rounded-xl border border-[#222D3A] bg-[#0B1016] py-2 pl-9 pr-8 text-xs text-[#E6EDF3] placeholder:text-[#5C6E82] outline-none transition-colors focus:border-emerald-500/60"
                />
                {searchInput && (
                  <button
                    type="button"
                    onClick={() => setSearchInput('')}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#6F8296] hover:text-[#E6EDF3] cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-1 border-t border-[#1B2430]">
              <select
                value={category}
                onChange={(e) => {
                  setCategory(e.target.value as CategoryType | '')
                  setPage(1)
                }}
                className={selectClass}
                aria-label="按内容性质筛选"
              >
                <option value="">全部性质（新增 + 调整）</option>
                {PUBLIC_CATEGORY_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>

              <select
                value={targetType}
                onChange={(e) => {
                  setTargetType(e.target.value as TargetType | '')
                  setPage(1)
                }}
                className={selectClass}
                aria-label="按对象类型筛选"
              >
                <option value="">全部类别</option>
                {TARGET_TYPE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>

              <select
                value={direction}
                onChange={(e) => {
                  setDirection(e.target.value as DirectionType | '')
                  setPage(1)
                }}
                className={selectClass}
                aria-label="按改动倾向筛选"
              >
                <option value="">全部倾向</option>
                {DIRECTION_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>

              <label className="inline-flex items-center gap-1.5 rounded-lg border border-[#222D3A] bg-[#0E141B] px-2.5 py-1.5 text-xs text-[#C9D3DE] cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={hasNote}
                  onChange={(e) => {
                    setHasNote(e.target.checked)
                    setPage(1)
                  }}
                  className="h-3.5 w-3.5 accent-emerald-500 rounded"
                />
                <span>仅看含公开批注</span>
              </label>

              <div className="ml-auto flex items-center gap-3 text-xs text-[#8B949E]">
                {hasActiveFilter && (
                  <button
                    type="button"
                    onClick={resetFilters}
                    className="inline-flex items-center gap-1 text-sky-400 hover:text-sky-300 cursor-pointer"
                  >
                    <RotateCcw className="h-3 w-3" />
                    重置筛选
                  </button>
                )}
                <span className="font-mono">本版本共 {total} 条匹配</span>
              </div>
            </div>
          </section>

          {/* 改动列表 */}
          {error ? (
            <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-5 text-sm text-red-200">
              加载失败：{error}
              {!IS_STATIC_MODE && '（请确认后端 FastAPI 服务已在 8000 端口启动）'}
            </div>
          ) : loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((k) => (
                <div key={k} className="h-32 animate-pulse rounded-xl border border-[#1E2834] bg-[#131A22]/70" />
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-[#263241] bg-[#10161D]/60 px-6 py-14 text-center">
              <p className="text-sm text-[#C9D3DE]">当前版本与筛选条件下没有匹配记录</p>
              <p className="mt-1 text-xs text-[#7D8E9F]">
                提示：可在上方切换「选择查看版本」（如从季中更新切到赛季开启），或切换「全模式」查看其他模式专属内容。
              </p>
              {hasActiveFilter && (
                <button
                  type="button"
                  onClick={resetFilters}
                  className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20 cursor-pointer"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  一键重置筛选
                </button>
              )}
            </div>
          ) : (
            <div className="space-y-3">
              {items.map((item) => (
                <ChangeCard key={item.id} item={item} showPatchLink={false} />
              ))}
            </div>
          )}

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-2 text-xs">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-lg border border-[#222D3A] bg-[#131A22] px-3 py-1.5 text-[#C9D3DE] disabled:opacity-40 hover:border-[#324254] cursor-pointer disabled:cursor-not-allowed"
              >
                上一页
              </button>
              <span className="font-mono text-[#8B949E]">
                {page} / {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded-lg border border-[#222D3A] bg-[#131A22] px-3 py-1.5 text-[#C9D3DE] disabled:opacity-40 hover:border-[#324254] cursor-pointer disabled:cursor-not-allowed"
              >
                下一页
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
