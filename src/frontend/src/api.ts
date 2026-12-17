import type {
  AuditReport,
  CategoryType,
  ChangeItemAdmin,
  ChangeItemPublic,
  DirectionCounts,
  DirectionType,
  FetchUrlResult,
  ModeType,
  PaginatedChanges,
  ParseJob,
  ParseResponse,
  PatchDetail,
  PatchListItem,
  PatchStatus,
  PatchType,
  ReleaseStage,
  ServerType,
  TargetType,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

/** 是否处于“纯静态只读导出模式”（不连接 FastAPI，直接读取打包的脱敏 JSON 快照） */
export const IS_STATIC_MODE = import.meta.env.VITE_DATA_MODE === 'static'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

interface PublicSnapshot {
  schema_version: string
  generated_at: string
  patches: PatchDetail[]
  changes: ChangeItemPublic[]
}

let snapshotPromise: Promise<PublicSnapshot> | null = null

function loadSnapshot(): Promise<PublicSnapshot> {
  if (!snapshotPromise) {
    const base = import.meta.env.BASE_URL.endsWith('/')
      ? import.meta.env.BASE_URL
      : `${import.meta.env.BASE_URL}/`
    snapshotPromise = fetch(`${base}data/public_snapshot.json`).then(async (res) => {
      if (!res.ok) {
        snapshotPromise = null
        throw new ApiError(res.status, '无法加载静态数据快照（data/public_snapshot.json）')
      }
      return (await res.json()) as PublicSnapshot
    })
  }
  return snapshotPromise
}

function matchesMode(modes: ModeType[], filterMode: ModeType): boolean {
  if (filterMode === 'all') return true
  return modes.includes(filterMode) || modes.includes('all')
}

function matchesQuery(item: ChangeItemPublic, rawQuery: string): boolean {
  const q = rawQuery.trim().toLowerCase()
  if (!q) return true
  const haystack = [
    item.target_name,
    item.parent_name ?? '',
    ...item.related_names,
    item.attribute_raw,
    item.attribute_std ?? '',
    item.change_summary,
    item.raw_snippet,
  ]
  return haystack.some((field) => field.toLowerCase().includes(q))
}

function computeCounts(items: ChangeItemPublic[], mode: ModeType): DirectionCounts {
  const counts: DirectionCounts = { buff: 0, nerf: 0, adjust: 0, rework: 0, new: 0, fix: 0, total: 0 }
  for (const it of items) {
    if (!matchesMode(it.modes, mode)) continue
    counts[it.direction] += 1
    counts.total += 1
  }
  return counts
}

function rejectStaticAdmin(): never {
  throw new ApiError(403, '当前为公开静态只读版本，不支持后台管理操作。')
}

async function request<T>(path: string, init?: RequestInit, adminToken?: string): Promise<T> {
  const headers = new Headers(init?.headers)
  if (!headers.has('Content-Type') && init?.body) {
    headers.set('Content-Type', 'application/json')
  }
  if (adminToken) {
    headers.set('X-Admin-Token', adminToken)
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })
  if (!res.ok) {
    let detail = `请求失败 (${res.status})`
    try {
      const data = (await res.json()) as { detail?: string }
      if (data.detail) detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)
    } catch {
      // ignore non-json body
    }
    throw new ApiError(res.status, detail)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export interface PatchesQuery {
  mode?: ModeType
  release_stage?: ReleaseStage
  include_archive?: boolean
}

export interface ChangesQuery {
  mode?: ModeType
  patch_id?: string
  release_stage?: ReleaseStage
  category?: CategoryType | ''
  target_type?: TargetType | ''
  direction?: DirectionType | ''
  q?: string
  has_note?: boolean
  page?: number
  page_size?: number
}

export const api = {
  // 前台公开接口（自动适配静态快照与在线 FastAPI）
  async listPatches(queryOrMode: PatchesQuery | ModeType = 'all'): Promise<PatchListItem[]> {
    const q: PatchesQuery = typeof queryOrMode === 'string' ? { mode: queryOrMode } : queryOrMode
    const mode = q.mode ?? 'all'
    const includeArchive = q.include_archive ?? true

    if (IS_STATIC_MODE) {
      const snap = await loadSnapshot()
      return snap.patches
        .filter((p) => {
          if (q.release_stage) return p.release_stage === q.release_stage
          if (!includeArchive) return p.release_stage === 'upcoming' || p.release_stage === 'current'
          return true
        })
        .map(({ raw_content: _raw, ...rest }) => ({
          ...rest,
          counts: computeCounts(
            snap.changes.filter((c) => c.patch_id === rest.id),
            mode,
          ),
        }))
    }
    const params = new URLSearchParams({ mode })
    if (q.release_stage) params.set('release_stage', q.release_stage)
    if (!includeArchive) params.set('include_archive', 'false')
    return request<PatchListItem[]>(`/api/patches?${params.toString()}`)
  },

  async getPatch(id: string): Promise<PatchDetail> {
    if (IS_STATIC_MODE) {
      const snap = await loadSnapshot()
      const found = snap.patches.find((p) => p.id === id)
      if (!found) throw new ApiError(404, '公告不存在或未发布')
      return found
    }
    return request<PatchDetail>(`/api/patches/${encodeURIComponent(id)}`)
  },

  async listChanges(query: ChangesQuery): Promise<PaginatedChanges> {
    if (IS_STATIC_MODE) {
      const snap = await loadSnapshot()
      const mode = query.mode ?? 'hazard'
      const page = query.page ?? 1
      const pageSize = query.page_size ?? 20
      const filtered = snap.changes.filter((it) => {
        if (!matchesMode(it.modes, mode)) return false
        if (query.patch_id && it.patch_id !== query.patch_id) return false
        if (query.release_stage && it.patch.release_stage !== query.release_stage) return false
        if (query.category && it.category !== query.category) return false
        if (query.target_type && it.target_type !== query.target_type) return false
        if (query.direction && it.direction !== query.direction) return false
        if (query.has_note && !it.has_public_note) return false
        if (query.q && !matchesQuery(it, query.q)) return false
        return true
      })
      const start = (page - 1) * pageSize
      return {
        items: filtered.slice(start, start + pageSize),
        total: filtered.length,
        page,
        page_size: pageSize,
      }
    }

    const params = new URLSearchParams()
    if (query.mode) params.set('mode', query.mode)
    if (query.patch_id) params.set('patch_id', query.patch_id)
    if (query.release_stage) params.set('release_stage', query.release_stage)
    if (query.category) params.set('category', query.category)
    if (query.target_type) params.set('target_type', query.target_type)
    if (query.direction) params.set('direction', query.direction)
    if (query.q && query.q.trim()) params.set('q', query.q.trim())
    if (query.has_note) params.set('has_note', 'true')
    if (query.page) params.set('page', String(query.page))
    if (query.page_size) params.set('page_size', String(query.page_size))
    return request<PaginatedChanges>(`/api/changes?${params.toString()}`)
  },

  // 后台管理接口（静态模式下全部禁用）
  verifyAdmin(token: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<{ ok: boolean }>('/api/admin/verify', { method: 'POST' }, token)
  },
  adminListPatches(token: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<PatchListItem[]>('/api/admin/patches', undefined, token)
  },
  adminGetPatch(token: string, id: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<PatchDetail>(`/api/admin/patches/${encodeURIComponent(id)}`, undefined, token)
  },
  adminCreatePatch(
    token: string,
    payload: {
      title: string
      patch_date: string
      patch_type: PatchType
      release_stage: ReleaseStage
      server: ServerType
      season_code: string | null
      season_name: string | null
      source_url: string | null
      summary: string | null
      raw_content: string
      status?: PatchStatus
    },
  ) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<PatchDetail>(
      '/api/admin/patches',
      { method: 'POST', body: JSON.stringify(payload) },
      token,
    )
  },
  adminUpdatePatch(
    token: string,
    id: string,
    payload: Partial<{
      title: string
      patch_date: string
      patch_type: PatchType
      release_stage: ReleaseStage
      server: ServerType
      season_code: string | null
      season_name: string | null
      source_url: string | null
      summary: string | null
      raw_content: string
      status: PatchStatus
    }>,
  ) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<PatchDetail>(
      `/api/admin/patches/${encodeURIComponent(id)}`,
      { method: 'PUT', body: JSON.stringify(payload) },
      token,
    )
  },
  adminDeletePatch(token: string, id: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<void>(`/api/admin/patches/${encodeURIComponent(id)}`, { method: 'DELETE' }, token)
  },
  adminFetchUrl(token: string, url: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<FetchUrlResult>(
      '/api/admin/fetch-url',
      { method: 'POST', body: JSON.stringify({ url }) },
      token,
    )
  },
  adminParsePatch(
    token: string,
    id: string,
    opts?: { replace_unverified?: boolean; replace_all?: boolean; block_ids?: string[]; enable_retry?: boolean },
  ) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<ParseResponse>(
      `/api/admin/patches/${encodeURIComponent(id)}/parse`,
      {
        method: 'POST',
        body: JSON.stringify({
          replace_unverified: opts?.replace_unverified ?? true,
          replace_all: opts?.replace_all ?? false,
          block_ids: opts?.block_ids ?? null,
          enable_retry: opts?.enable_retry ?? true,
        }),
      },
      token,
    )
  },
  adminGetPatchAudit(token: string, id: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<AuditReport>(`/api/admin/patches/${encodeURIComponent(id)}/audit`, undefined, token)
  },
  adminListParseJobs(token: string, id: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<ParseJob[]>(`/api/admin/patches/${encodeURIComponent(id)}/jobs`, undefined, token)
  },
  adminListChanges(token: string, patchId: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<ChangeItemAdmin[]>(
      `/api/admin/changes?patch_id=${encodeURIComponent(patchId)}`,
      undefined,
      token,
    )
  },
  adminCreateChange(token: string, payload: Omit<ChangeItemAdmin, 'id' | 'created_at' | 'updated_at'>) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<ChangeItemAdmin>(
      '/api/admin/changes',
      { method: 'POST', body: JSON.stringify(payload) },
      token,
    )
  },
  adminUpdateChange(
    token: string,
    id: string,
    payload: Partial<Omit<ChangeItemAdmin, 'id' | 'patch_id' | 'created_at' | 'updated_at'>>,
  ) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<ChangeItemAdmin>(
      `/api/admin/changes/${encodeURIComponent(id)}`,
      { method: 'PUT', body: JSON.stringify(payload) },
      token,
    )
  },
  adminDeleteChange(token: string, id: string) {
    if (IS_STATIC_MODE) rejectStaticAdmin()
    return request<void>(`/api/admin/changes/${encodeURIComponent(id)}`, { method: 'DELETE' }, token)
  },
}
