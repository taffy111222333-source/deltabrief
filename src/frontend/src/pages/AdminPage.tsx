import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  Download,
  Loader2,
  Lock,
  LogOut,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Undo2,
} from 'lucide-react'
import { ApiError, IS_STATIC_MODE, api } from '../api'
import { AdminChangeRow } from '../components/AdminChangeRow'
import { CoveragePanel } from '../components/CoveragePanel'
import {
  PATCH_TYPE_OPTIONS,
  RELEASE_STAGE_META,
  RELEASE_STAGE_OPTIONS,
  STATUS_META,
  isHomepageOnlyUrl,
} from '../constants'
import type {
  AuditBlock,
  AuditReport,
  ChangeItemAdmin,
  ModeType,
  ParseJob,
  PatchDetail,
  PatchListItem,
  PatchType,
  ReleaseStage,
  ServerType,
} from '../types'

const TOKEN_STORAGE_KEY = 'deltabrief_admin_token'

interface PatchFormState {
  title: string
  patch_date: string
  patch_type: PatchType
  release_stage: ReleaseStage
  server: ServerType
  season_code: string
  season_name: string
  source_url: string
  summary: string
  raw_content: string
}

const emptyForm = (): PatchFormState => ({
  title: '',
  patch_date: new Date().toISOString().slice(0, 10),
  patch_type: 'mid_season',
  release_stage: 'current',
  server: 'cn',
  season_code: 'S12',
  season_name: '微光',
  source_url: '',
  summary: '',
  raw_content: '',
})

export function AdminPage() {
  if (IS_STATIC_MODE) {
    return (
      <div className="mx-auto mt-14 max-w-md rounded-2xl border border-[#222D3A] bg-[#131A22] p-6 text-center space-y-3">
        <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl border border-sky-500/30 bg-sky-500/10 text-sky-400">
          <Lock className="h-4 w-4" />
        </div>
        <h1 className="text-base font-semibold text-[#E6EDF3]">当前为静态只读展示版</h1>
        <p className="text-xs leading-relaxed text-[#8B949E]">
          此版本由脱敏后的公开快照构建，不包含后台管理接口、API 密钥、草稿或私密批注数据。如需录入新公告或运行 AI 拆解，请在本地完整版打开。
        </p>
        <Link
          to="/"
          className="inline-flex items-center justify-center rounded-xl bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-500"
        >
          返回改动情报首页
        </Link>
      </div>
    )
  }

  return <AdminWorkbench />
}

function AdminWorkbench() {
  const [token, setToken] = useState<string>(() => sessionStorage.getItem(TOKEN_STORAGE_KEY) || '')
  const [tokenInput, setTokenInput] = useState('')
  const [unlocked, setUnlocked] = useState(false)
  const [authError, setAuthError] = useState<string | null>(null)
  const [verifying, setVerifying] = useState(false)

  const [patches, setPatches] = useState<PatchListItem[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [selectedPatch, setSelectedPatch] = useState<PatchDetail | null>(null)
  const [form, setForm] = useState<PatchFormState>(emptyForm)
  const [items, setItems] = useState<ChangeItemAdmin[]>([])
  const [jobs, setJobs] = useState<ParseJob[]>([])
  const [audit, setAudit] = useState<AuditReport | null>(null)
  const [retryingBlockId, setRetryingBlockId] = useState<string | null>(null)
  const [itemFilter, setItemFilter] = useState<'all' | 'unverified' | 'hidden'>('all')
  const [newItemId, setNewItemId] = useState<string | null>(null)

  const [busy, setBusy] = useState<string | null>(null)
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const handleAuthFailure = useCallback((err: unknown) => {
    if (err instanceof ApiError && err.status === 401) {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY)
      setToken('')
      setUnlocked(false)
      setAuthError('口令已失效，请重新输入。')
      return true
    }
    return false
  }, [])

  const loadPatchList = useCallback(
    async (activeToken: string, keepSelection = true) => {
      const list = await api.adminListPatches(activeToken)
      setPatches(list)
      if (!keepSelection && list.length > 0) {
        setSelectedId(list[0].id)
      }
      return list
    },
    [],
  )

  const loadPatchDetail = useCallback(async (activeToken: string, id: string) => {
    const [detail, changeList, jobList, auditReport] = await Promise.all([
      api.adminGetPatch(activeToken, id),
      api.adminListChanges(activeToken, id),
      api.adminListParseJobs(activeToken, id),
      api.adminGetPatchAudit(activeToken, id).catch(() => null),
    ])
    setSelectedPatch(detail)
    setForm({
      title: detail.title,
      patch_date: detail.patch_date,
      patch_type: detail.patch_type,
      release_stage: detail.release_stage,
      server: detail.server,
      season_code: detail.season_code ?? '',
      season_name: detail.season_name ?? '',
      source_url: detail.source_url ?? '',
      summary: detail.summary ?? '',
      raw_content: detail.raw_content,
    })
    setItems(changeList)
    setJobs(jobList)
    setAudit(auditReport)
  }, [])

  // 若 sessionStorage 已有 token，自动校验
  useEffect(() => {
    if (!token) return
    setVerifying(true)
    api
      .verifyAdmin(token)
      .then(() => {
        setUnlocked(true)
        return loadPatchList(token, false)
      })
      .catch((err) => {
        if (!handleAuthFailure(err)) {
          setAuthError('无法连接后端服务（请确认 FastAPI 已运行）')
        }
      })
      .finally(() => setVerifying(false))
  }, [token, loadPatchList, handleAuthFailure])

  useEffect(() => {
    if (!unlocked || !token || !selectedId) return
    loadPatchDetail(token, selectedId).catch((err) => {
      if (!handleAuthFailure(err)) {
        setBanner({ type: 'err', text: (err as Error).message })
      }
    })
  }, [unlocked, token, selectedId, loadPatchDetail, handleAuthFailure])

  const handleUnlock = async (e: React.FormEvent) => {
    e.preventDefault()
    const candidate = tokenInput.trim()
    if (!candidate) return
    setVerifying(true)
    setAuthError(null)
    try {
      await api.verifyAdmin(candidate)
      sessionStorage.setItem(TOKEN_STORAGE_KEY, candidate)
      setToken(candidate)
      setUnlocked(true)
      await loadPatchList(candidate, false)
    } catch (err) {
      setAuthError(err instanceof ApiError && err.status === 401 ? '口令不正确' : (err as Error).message)
    } finally {
      setVerifying(false)
    }
  }

  const handleLock = () => {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    setToken('')
    setTokenInput('')
    setUnlocked(false)
    setSelectedId(null)
    setSelectedPatch(null)
    setItems([])
    setJobs([])
  }

  const startNewPatch = () => {
    setSelectedId(null)
    setSelectedPatch(null)
    setForm(emptyForm())
    setItems([])
    setJobs([])
    setAudit(null)
    setBanner(null)
  }

  const refreshAudit = useCallback(
    async (patchId: string) => {
      try {
        const rep = await api.adminGetPatchAudit(token, patchId)
        setAudit(rep)
      } catch {
        // ignore transient audit refresh error
      }
    },
    [token],
  )

  const handleFetchUrl = async () => {
    const url = form.source_url.trim()
    if (!url) {
      setBanner({ type: 'err', text: '请先在下方填入 Steam 官方公告详情页链接。' })
      return
    }
    setBusy('fetch')
    setBanner(null)
    try {
      const res = await api.adminFetchUrl(token, url)
      setForm((prev) => ({
        ...prev,
        title: prev.title.trim() ? prev.title : res.title,
        patch_date: res.patch_date || prev.patch_date,
        source_url: res.source_url,
        raw_content: res.raw_content,
      }))
      const warnText = res.warnings.length ? `（${res.warnings.join(' ')}）` : ''
      setBanner({
        type: 'ok',
        text: `已成功拉取官方原文：${res.char_count} 字 / ${res.line_count} 行。${warnText} 请点「保存公告」后再点「AI 自动拆解」。`,
      })
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
    } finally {
      setBusy(null)
    }
  }

  const savePatch = async (): Promise<PatchDetail | null> => {
    if (!form.title.trim() || !form.raw_content.trim()) {
      setBanner({ type: 'err', text: '请先填写公告标题与公告原文。' })
      return null
    }
    setBusy('save')
    setBanner(null)
    try {
      const payload = {
        title: form.title.trim(),
        patch_date: form.patch_date,
        patch_type: form.patch_type,
        release_stage: form.release_stage,
        server: form.server,
        season_code: form.season_code.trim() || null,
        season_name: form.season_name.trim() || null,
        source_url: form.source_url.trim() || null,
        summary: form.summary.trim() || null,
        raw_content: form.raw_content,
      }
      let saved: PatchDetail
      if (selectedPatch) {
        saved = await api.adminUpdatePatch(token, selectedPatch.id, payload)
      } else {
        saved = await api.adminCreatePatch(token, { ...payload, status: 'draft' })
        setSelectedId(saved.id)
      }
      setSelectedPatch(saved)
      await Promise.all([loadPatchList(token, true), refreshAudit(saved.id)])
      setBanner({ type: 'ok', text: '公告已保存。' })
      return saved
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
      return null
    } finally {
      setBusy(null)
    }
  }

  const handleParse = async () => {
    const saved = await savePatch()
    if (!saved) return
    setBusy('parse')
    setBanner(null)
    try {
      const res = await api.adminParsePatch(token, saved.id, { replace_unverified: true })
      setItems(res.items)
      if (res.summary && !form.summary.trim()) {
        setForm((prev) => ({ ...prev, summary: res.summary ?? '' }))
      }
      setJobs((prev) => [res.job, ...prev])
      if (res.audit) setAudit(res.audit)
      await loadPatchList(token, true)
      const cov = res.job.coverage_ratio !== null ? `，覆盖率 ${(res.job.coverage_ratio * 100).toFixed(1)}%（未覆盖 ${res.job.missing_count} / 告警 ${res.job.warning_count}）` : ''
      setBanner({
        type: 'ok',
        text: `AI 拆解完成：模型 ${res.job.model_name}（${res.job.prompt_version}），拆出 ${res.job.parsed_count} 条，耗时 ${(res.job.latency_ms / 1000).toFixed(1)}s${cov}。`,
      })
    } catch (err) {
      if (!handleAuthFailure(err)) {
        setBanner({ type: 'err', text: (err as Error).message })
        api.adminListParseJobs(token, saved.id).then(setJobs).catch(() => {})
      }
    } finally {
      setBusy(null)
    }
  }

  const togglePublish = async () => {
    if (!selectedPatch) return
    const nextStatus = selectedPatch.status === 'published' ? 'draft' : 'published'
    setBusy('publish')
    setBanner(null)
    try {
      const updated = await api.adminUpdatePatch(token, selectedPatch.id, { status: nextStatus })
      setSelectedPatch(updated)
      await loadPatchList(token, true)
      setBanner({
        type: 'ok',
        text: nextStatus === 'published' ? '版本已发布，前台首页与版本档案已同步生效。' : '已撤回为草稿，前台不再展示。',
      })
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
    } finally {
      setBusy(null)
    }
  }

  const handleDeletePatch = async () => {
    if (!selectedPatch) return
    if (!window.confirm(`确定删除公告「${selectedPatch.title}」及其全部改动条目吗？此操作不可撤销。`)) return
    setBusy('delete')
    try {
      await api.adminDeletePatch(token, selectedPatch.id)
      const list = await loadPatchList(token, false)
      if (list.length === 0) startNewPatch()
      setBanner({ type: 'ok', text: '公告已删除。' })
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
    } finally {
      setBusy(null)
    }
  }

  const handleRetryBlock = async (blockId: string) => {
    if (!selectedPatch) return
    setRetryingBlockId(blockId)
    setBanner(null)
    try {
      const res = await api.adminParsePatch(token, selectedPatch.id, {
        replace_unverified: false,
        block_ids: [blockId],
      })
      setItems(res.items)
      setJobs((prev) => [res.job, ...prev])
      if (res.audit) setAudit(res.audit)
      await loadPatchList(token, true)
      setBanner({ type: 'ok', text: `已完成对 ${blockId} 所在单元的定向补抽（新增 ${res.job.parsed_count} 条）。` })
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
    } finally {
      setRetryingBlockId(null)
    }
  }

  const handleAddManualItem = async (fromBlock?: AuditBlock) => {
    let targetPatch = selectedPatch
    if (!targetPatch) {
      targetPatch = await savePatch()
      if (!targetPatch) return
    }
    const inferredModes: ModeType[] = fromBlock?.inferred_mode
      ? (fromBlock.inferred_mode.split(',').filter((m) => ['hazard', 'warfare', 'black_tide', 'all'].includes(m)) as ModeType[])
      : ['hazard']
    try {
      const created = await api.adminCreateChange(token, {
        patch_id: targetPatch.id,
        sort_order: items.length + 1,
        category: 'balance',
        modes: inferredModes.length ? inferredModes : ['hazard'],
        target_type: 'weapon',
        parent_name: fromBlock?.parent_bullet ? fromBlock.parent_bullet.replace(/^[●○■\-]\s*/, '') : null,
        target_name: '待填写对象',
        related_names: [],
        attribute_raw: '待填写属性',
        attribute_std: null,
        value_type: 'exact',
        value_before: null,
        value_after: null,
        unit: null,
        value_before_num: null,
        value_after_num: null,
        delta_num: null,
        direction: 'adjust',
        impact_level: 'mid',
        change_summary: fromBlock ? fromBlock.text : '请填写一句话改动摘要',
        dev_intent: null,
        raw_snippet: fromBlock ? fromBlock.text : '请粘贴对应原文摘录',
        source_block_ids: fromBlock ? [fromBlock.id] : [],
        research_note: null,
        is_note_public: false,
        is_verified: false,
        is_visible: true,
      })
      setItems((prev) => [...prev, created])
      setNewItemId(created.id)
      setItemFilter('all')
      await Promise.all([loadPatchList(token, true), refreshAudit(targetPatch.id)])
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
    }
  }

  const handleSaveItem = async (
    id: string,
    patch: Partial<Omit<ChangeItemAdmin, 'id' | 'patch_id' | 'created_at' | 'updated_at'>>,
  ) => {
    try {
      const updated = await api.adminUpdateChange(token, id, patch)
      setItems((prev) => prev.map((it) => (it.id === id ? updated : it)))
      await Promise.all([loadPatchList(token, true), refreshAudit(updated.patch_id)])
      setBanner({ type: 'ok', text: `条目「${updated.target_name}」已保存。` })
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
      throw err
    }
  }

  const handleDeleteItem = async (id: string) => {
    try {
      await api.adminDeleteChange(token, id)
      setItems((prev) => prev.filter((it) => it.id !== id))
      if (selectedPatch) {
        await Promise.all([loadPatchList(token, true), refreshAudit(selectedPatch.id)])
      } else {
        await loadPatchList(token, true)
      }
    } catch (err) {
      if (!handleAuthFailure(err)) setBanner({ type: 'err', text: (err as Error).message })
    }
  }

  // 未解锁态
  if (!unlocked) {
    return (
      <div className="mx-auto mt-14 max-w-sm rounded-2xl border border-[#222D3A] bg-[#131A22] p-6 shadow-xl">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            <Lock className="h-4 w-4" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-[#E6EDF3]">管理台解锁</h1>
            <p className="text-xs text-[#8B949E]">
              输入 <code className="text-[#C9D3DE]">src/backend/.env</code> 中的{' '}
              <code className="text-[#C9D3DE]">ADMIN_TOKEN</code>
            </p>
          </div>
        </div>

        <form onSubmit={handleUnlock} className="mt-5 space-y-3">
          <input
            type="password"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="请输入管理员口令"
            autoFocus
            className="w-full rounded-xl border border-[#222D3A] bg-[#0B1016] px-3 py-2 text-sm text-[#E6EDF3] outline-none focus:border-emerald-500/60"
          />
          {authError && <p className="text-xs text-red-400">{authError}</p>}
          <button
            type="submit"
            disabled={verifying}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50 cursor-pointer"
          >
            {verifying && <Loader2 className="h-4 w-4 animate-spin" />}
            解锁进入
          </button>
        </form>
      </div>
    )
  }

  const filteredItems = items.filter((it) => {
    if (itemFilter === 'unverified') return !it.is_verified
    if (itemFilter === 'hidden') return !it.is_visible
    return true
  })
  const latestJob = jobs[0]
  const inputCls =
    'w-full rounded-lg border border-[#222D3A] bg-[#0B1016] px-3 py-2 text-xs text-[#E6EDF3] outline-none focus:border-emerald-500/60'

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-[260px_1fr]">
      {/* 左侧公告列表 */}
      <aside className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={startNewPatch}
            className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2 text-xs font-medium text-white hover:bg-emerald-500 cursor-pointer"
          >
            <Plus className="h-3.5 w-3.5" />
            新建公告
          </button>
          <button
            type="button"
            onClick={handleLock}
            title="退出锁定"
            className="rounded-xl border border-[#222D3A] bg-[#131A22] p-2 text-[#8B949E] hover:text-[#E6EDF3] cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-1.5">
          {patches.map((p) => {
            const active = p.id === selectedId
            const st = STATUS_META[p.status]
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setSelectedId(p.id)
                  setBanner(null)
                }}
                className={`w-full rounded-xl border p-3 text-left transition-colors cursor-pointer ${
                  active
                    ? 'border-emerald-500/45 bg-emerald-500/10'
                    : 'border-[#222D3A] bg-[#131A22]/80 hover:border-[#324254]'
                }`}
              >
                <div className="flex items-center justify-between gap-1 text-[10px]">
                  <span className="font-mono text-[#8B949E]">{p.patch_date}</span>
                  <div className="flex items-center gap-1">
                    <span className={`rounded border px-1 py-0.2 ${RELEASE_STAGE_META[p.release_stage].badgeClass}`}>
                      {p.release_stage === 'upcoming' ? '预告' : p.release_stage === 'current' ? '当前' : '归档'}
                    </span>
                    <span className={`rounded border px-1.5 py-0.2 ${st.className}`}>{st.label}</span>
                  </div>
                </div>
                <p className="mt-1 line-clamp-2 text-xs font-medium text-[#E6EDF3]">{p.title}</p>
                <p className="mt-1 font-mono text-[10px] text-[#6F8296]">{p.counts.total} 条改动</p>
              </button>
            )
          })}
        </div>
      </aside>

      {/* 右侧编辑与拆解区 */}
      <section className="space-y-5 min-w-0">
        {banner && (
          <div
            className={`rounded-xl border px-4 py-3 text-xs leading-relaxed ${
              banner.type === 'ok'
                ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-200'
                : 'border-red-500/35 bg-red-500/10 text-red-200'
            }`}
          >
            {banner.text}
          </div>
        )}

        {/* 公告表单 */}
        <div className="rounded-2xl border border-[#222D3A] bg-[#131A22] p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h1 className="text-base font-semibold text-[#E6EDF3]">
              {selectedPatch ? '编辑公告' : '新建公告草稿'}
            </h1>
            {selectedPatch && (
              <span className={`rounded-md border px-2 py-0.5 text-xs ${STATUS_META[selectedPatch.status].className}`}>
                {STATUS_META[selectedPatch.status].label}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-[11px] text-[#8B949E] sm:col-span-2">
              <span>公告标题 *</span>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="如：S12「微光」赛季季中平衡性调整"
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>发布 / 生效日期 *</span>
              <input
                type="date"
                value={form.patch_date}
                onChange={(e) => setForm({ ...form, patch_date: e.target.value })}
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>更新类型</span>
              <select
                value={form.patch_type}
                onChange={(e) => setForm({ ...form, patch_type: e.target.value as PatchType })}
                className={inputCls}
              >
                {PATCH_TYPE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E] sm:col-span-2">
              <span>版本阶段（决定是否出现在首页）</span>
              <select
                value={form.release_stage}
                onChange={(e) => setForm({ ...form, release_stage: e.target.value as ReleaseStage })}
                className={inputCls}
              >
                {RELEASE_STAGE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>赛季代号</span>
              <input
                value={form.season_code}
                onChange={(e) => setForm({ ...form, season_code: e.target.value })}
                placeholder="如 S12"
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>赛季名称</span>
              <input
                value={form.season_name}
                onChange={(e) => setForm({ ...form, season_name: e.target.value })}
                placeholder="如 微光"
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>区服</span>
              <select
                value={form.server}
                onChange={(e) => setForm({ ...form, server: e.target.value as ServerType })}
                className={inputCls}
              >
                <option value="cn">国服 (CN)</option>
                <option value="global">国际服 (Global)</option>
              </select>
            </label>
            <div className="space-y-1 text-[11px] text-[#8B949E] sm:col-span-2">
              <label className="block">官方公告详情页直达链接（支持 Steam 中文公告一键拉取，勿只填首页）</label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  value={form.source_url}
                  onChange={(e) => setForm({ ...form, source_url: e.target.value })}
                  placeholder="如：https://store.steampowered.com/news/app/2507950/view/... 或 df.qq.com newsdetail 链接"
                  className={`${inputCls} flex-1`}
                />
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleFetchUrl}
                  className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg border border-sky-500/40 bg-sky-500/15 px-3 py-2 text-xs font-medium text-sky-200 hover:bg-sky-500/25 disabled:opacity-50 cursor-pointer"
                >
                  {busy === 'fetch' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Download className="h-3.5 w-3.5" />
                  )}
                  一键拉取原文
                </button>
              </div>
              {isHomepageOnlyUrl(form.source_url) && (
                <p className="text-[11px] text-amber-400">
                  提示：当前链接看起来是官网首页，建议换成该期具体公告的详情页链接。
                </p>
              )}
            </div>
            <label className="space-y-1 text-[11px] text-[#8B949E] sm:col-span-2">
              <span>一句话版本速览（留空时 AI 拆解会自动生成）</span>
              <input
                value={form.summary}
                onChange={(e) => setForm({ ...form, summary: e.target.value })}
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E] sm:col-span-2">
              <span>公告完整原文 *</span>
              <textarea
                rows={8}
                value={form.raw_content}
                onChange={(e) => setForm({ ...form, raw_content: e.target.value })}
                placeholder="直接从官网复制整篇更新公告粘贴到这里…"
                className={`${inputCls} leading-relaxed font-mono`}
              />
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              disabled={busy !== null}
              onClick={savePatch}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#2C3A4B] bg-[#1A2430] px-3.5 py-2 text-xs font-medium text-[#E6EDF3] hover:bg-[#223040] disabled:opacity-50 cursor-pointer"
            >
              {busy === 'save' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
              保存公告
            </button>

            <button
              type="button"
              disabled={busy !== null}
              onClick={handleParse}
              className="inline-flex items-center gap-1.5 rounded-xl bg-sky-600 px-3.5 py-2 text-xs font-medium text-white hover:bg-sky-500 disabled:opacity-50 cursor-pointer"
            >
              {busy === 'parse' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              {busy === 'parse' ? 'AI 拆解中…' : 'AI 自动拆解（保留已核对）'}
            </button>

            {selectedPatch && (
              <>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={togglePublish}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium disabled:opacity-50 cursor-pointer ${
                    selectedPatch.status === 'published'
                      ? 'border border-amber-500/35 bg-amber-500/10 text-amber-300 hover:bg-amber-500/20'
                      : 'bg-emerald-600 text-white hover:bg-emerald-500'
                  }`}
                >
                  {selectedPatch.status === 'published' ? (
                    <>
                      <Undo2 className="h-3.5 w-3.5" />
                      撤回为草稿
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      确认并发布
                    </>
                  )}
                </button>

                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleDeletePatch}
                  className="ml-auto inline-flex items-center gap-1.5 rounded-xl border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300 hover:bg-red-500/20 disabled:opacity-50 cursor-pointer"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  删除公告
                </button>
              </>
            )}
          </div>

          {latestJob && (
            <div className="rounded-lg border border-[#1E2834] bg-[#0B1016] px-3 py-2 text-[11px] font-mono text-[#8B949E] flex flex-wrap gap-x-4 gap-y-1">
              <span>最近解析：{latestJob.status}</span>
              <span>模型：{latestJob.model_name}</span>
              <span>Prompt：{latestJob.prompt_version}</span>
              <span>条目：{latestJob.parsed_count}</span>
              <span>耗时：{(latestJob.latency_ms / 1000).toFixed(1)}s</span>
              <span>
                Tokens：{latestJob.prompt_tokens} / {latestJob.output_tokens}
              </span>
              {latestJob.coverage_ratio !== null && (
                <span className="text-emerald-300">
                  覆盖率：{(latestJob.coverage_ratio * 100).toFixed(1)}%（漏项 {latestJob.missing_count} / 告警{' '}
                  {latestJob.warning_count}）
                </span>
              )}
            </div>
          )}
        </div>

        {/* 覆盖率与三色原文对照面板 */}
        {selectedPatch && (
          <CoveragePanel
            audit={audit}
            retryingBlockId={retryingBlockId}
            onRetryBlock={handleRetryBlock}
            onCreateFromBlock={(blk) => handleAddManualItem(blk)}
          />
        )}

        {/* 改动条目审核列表 */}
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-[#E6EDF3]">改动条目 ({items.length})</h2>
              <div className="inline-flex rounded-lg border border-[#222D3A] bg-[#0B1016] p-0.5 text-[11px]">
                {(
                  [
                    ['all', '全部'],
                    ['unverified', `待核对 (${items.filter((i) => !i.is_verified).length})`],
                    ['hidden', `已隐藏 (${items.filter((i) => !i.is_visible).length})`],
                  ] as const
                ).map(([k, label]) => (
                  <button
                    key={k}
                    type="button"
                    onClick={() => setItemFilter(k)}
                    className={`rounded-md px-2 py-0.5 cursor-pointer ${
                      itemFilter === k ? 'bg-[#1A2430] text-[#E6EDF3]' : 'text-[#8B949E]'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <button
              type="button"
              onClick={() => handleAddManualItem()}
              className="inline-flex items-center gap-1 rounded-lg border border-[#2C3A4B] bg-[#131A22] px-3 py-1.5 text-xs text-[#E6EDF3] hover:bg-[#1C2530] cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
              手动新增条目
            </button>
          </div>

          {filteredItems.length === 0 ? (
            <div className="rounded-xl border border-dashed border-[#263241] p-8 text-center text-xs text-[#7D8E9F]">
              暂无条目。可点击上方「AI 自动拆解」（需先在 <code className="text-[#C9D3DE]">src/backend/.env</code> 填入 API Key），或直接点击「手动新增条目」。
            </div>
          ) : (
            <div className="space-y-2">
              {filteredItems.map((it) => (
                <AdminChangeRow
                  key={it.id}
                  item={it}
                  defaultExpanded={it.id === newItemId}
                  onSave={handleSaveItem}
                  onDelete={handleDeleteItem}
                />
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
