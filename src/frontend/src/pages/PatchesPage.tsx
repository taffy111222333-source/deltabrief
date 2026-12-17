import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Calendar, ExternalLink } from 'lucide-react'
import { api } from '../api'
import { DirectionBar } from '../components/DirectionBar'
import { PATCH_TYPE_LABEL, RELEASE_STAGE_META, formatSeasonTag } from '../constants'
import type { PatchListItem } from '../types'

export function PatchesPage() {
  const [patches, setPatches] = useState<PatchListItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .listPatches('all')
      .then(setPatches)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-[#E6EDF3]">版本档案</h1>
        <p className="mt-1 text-xs text-[#8B949E]">
          按发布日期倒序归档已发布的《三角洲行动》官方更新公告与改动倾向分布。
        </p>
      </div>

      {error ? (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-5 text-sm text-red-200">
          加载失败：{error}
        </div>
      ) : loading ? (
        <div className="space-y-3">
          {[1, 2].map((k) => (
            <div key={k} className="h-36 animate-pulse rounded-xl border border-[#1E2834] bg-[#131A22]/70" />
          ))}
        </div>
      ) : patches.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[#263241] bg-[#10161D]/60 p-12 text-center text-sm text-[#8B949E]">
          暂无已发布公告，请前往「管理台」录入并发布。
        </div>
      ) : (
        <div className="relative space-y-4 pl-5 before:absolute before:left-[7px] before:top-3 before:bottom-3 before:w-px before:bg-[#222D3A]">
          {patches.map((patch) => {
            const seasonTag = formatSeasonTag(patch.season_code, patch.season_name)
            return (
              <article
                key={patch.id}
                className="relative rounded-2xl border border-[#222D3A] bg-[#131A22]/90 p-5 transition-colors hover:border-[#324254]"
              >
                <span className="absolute -left-[19px] top-6 h-3 w-3 rounded-full border-2 border-[#0B0F14] bg-emerald-400" />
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
                    <span className="text-[#6F8296] uppercase font-mono">{patch.server}</span>
                  </div>

                  {patch.source_url && (
                    <a
                      href={patch.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[#7D8E9F] hover:text-sky-300"
                    >
                      官网原文
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>

                <Link to={`/patches/${patch.id}`} className="mt-2.5 block group">
                  <h2 className="text-base font-semibold text-[#E6EDF3] group-hover:text-emerald-300 transition-colors">
                    {patch.title}
                  </h2>
                </Link>

                {patch.summary && (
                  <p className="mt-1.5 text-xs sm:text-sm leading-relaxed text-[#9FB0C2]">{patch.summary}</p>
                )}

                <div className="mt-4">
                  <DirectionBar counts={patch.counts} />
                </div>

                <div className="mt-3 flex justify-end">
                  <Link
                    to={`/patches/${patch.id}`}
                    className="inline-flex items-center gap-1 text-xs font-medium text-emerald-400 hover:text-emerald-300"
                  >
                    进入版本详情
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
