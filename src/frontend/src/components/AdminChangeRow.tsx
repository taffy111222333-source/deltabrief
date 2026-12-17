import { useEffect, useState } from 'react'
import { Check, ChevronDown, ChevronUp, Eye, EyeOff, Globe, Lock, Save, Trash2 } from 'lucide-react'
import {
  CATEGORY_OPTIONS,
  DIRECTION_META,
  DIRECTION_OPTIONS,
  IMPACT_OPTIONS,
  MODE_OPTIONS,
  TARGET_TYPE_OPTIONS,
  VALUE_TYPE_OPTIONS,
  formatModes,
} from '../constants'
import type {
  CategoryType,
  ChangeItemAdmin,
  DirectionType,
  ImpactLevel,
  ModeType,
  TargetType,
  ValueType,
} from '../types'

interface Props {
  item: ChangeItemAdmin
  onSave: (id: string, patch: Partial<Omit<ChangeItemAdmin, 'id' | 'patch_id' | 'created_at' | 'updated_at'>>) => Promise<void>
  onDelete: (id: string) => Promise<void>
  defaultExpanded?: boolean
}

export function AdminChangeRow({ item, onSave, onDelete, defaultExpanded = false }: Props) {
  const [expanded, setExpanded] = useState(defaultExpanded)
  const [draft, setDraft] = useState<ChangeItemAdmin>(item)
  const [relatedText, setRelatedText] = useState(item.related_names.join(', '))
  const [saving, setSaving] = useState(false)
  const [dirty, setDirty] = useState(false)

  useEffect(() => {
    setDraft(item)
    setRelatedText(item.related_names.join(', '))
    setDirty(false)
  }, [item])

  const update = <K extends keyof ChangeItemAdmin>(key: K, value: ChangeItemAdmin[K]) => {
    setDraft((prev) => ({ ...prev, [key]: value }))
    setDirty(true)
  }

  const toggleMode = (m: ModeType) => {
    setDirty(true)
    setDraft((prev) => {
      if (m === 'all') return { ...prev, modes: ['all'] }
      const withoutAll = prev.modes.filter((x) => x !== 'all')
      const exists = withoutAll.includes(m)
      const next = exists ? withoutAll.filter((x) => x !== m) : [...withoutAll, m]
      return { ...prev, modes: next.length ? next : ['hazard'] }
    })
  }

  const handleSave = async () => {
    setSaving(true)
    try {
      const related_names = relatedText
        .split(/[,，]/)
        .map((s) => s.trim())
        .filter(Boolean)
      const toNum = (v: string | null): number | null => {
        if (!v || !v.trim()) return null
        const n = Number(v.trim())
        return Number.isFinite(n) ? n : null
      }
      const isExact = draft.value_type === 'exact'
      await onSave(item.id, {
        sort_order: draft.sort_order,
        category: draft.category,
        modes: draft.modes,
        target_type: draft.target_type,
        parent_name: draft.parent_name,
        target_name: draft.target_name,
        related_names,
        attribute_raw: draft.attribute_raw,
        attribute_std: draft.attribute_std,
        value_type: draft.value_type,
        value_before: draft.value_before,
        value_after: draft.value_after,
        unit: draft.unit,
        value_before_num: isExact ? toNum(draft.value_before) : null,
        value_after_num: isExact ? toNum(draft.value_after) : null,
        direction: draft.direction,
        impact_level: draft.impact_level,
        change_summary: draft.change_summary,
        dev_intent: draft.dev_intent,
        raw_snippet: draft.raw_snippet,
        source_block_ids: draft.source_block_ids,
        research_note: draft.research_note,
        is_note_public: draft.is_note_public,
        is_verified: draft.is_verified,
        is_visible: draft.is_visible,
      })
      setDirty(false)
    } finally {
      setSaving(false)
    }
  }

  const meta = DIRECTION_META[draft.direction]
  const inputCls =
    'w-full rounded-lg border border-[#222D3A] bg-[#0B1016] px-2.5 py-1.5 text-xs text-[#E6EDF3] outline-none focus:border-emerald-500/60'

  return (
    <div
      className={`rounded-xl border transition-colors ${
        !draft.is_visible
          ? 'border-[#1E2630] bg-[#0E1319]/60 opacity-75'
          : dirty
            ? 'border-amber-500/45 bg-[#131A22]'
            : 'border-[#222D3A] bg-[#131A22]'
      }`}
    >
      {/* 折叠摘要行 */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5">
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="flex flex-1 min-w-0 items-center gap-2 text-left cursor-pointer"
        >
          <span className={`shrink-0 rounded border px-1.5 py-0.5 text-[11px] font-medium ${meta.badgeClass}`}>
            {meta.arrow} {meta.label}
          </span>
          <span className="truncate text-xs font-semibold text-[#E6EDF3]">
            {draft.parent_name ? `${draft.parent_name} · ` : ''}
            {draft.target_name}
          </span>
          <span className="hidden sm:inline shrink-0 rounded bg-[#0B1016] px-1.5 py-0.5 text-[10px] text-[#8B949E]">
            {formatModes(draft.modes)}
          </span>
          <span className="hidden md:inline truncate text-xs text-[#7D8E9F]">{draft.change_summary}</span>
        </button>

        <div className="flex shrink-0 items-center gap-1.5">
          {draft.source_block_ids.length > 0 && (
            <span
              className="hidden sm:inline rounded bg-[#0B1016] border border-[#222D3A] px-1.5 py-0.5 font-mono text-[10px] text-[#7D8E9F]"
              title={`对应原文行：${draft.source_block_ids.join(', ')}`}
            >
              {draft.source_block_ids.length === 1
                ? draft.source_block_ids[0]
                : `${draft.source_block_ids[0]}..${draft.source_block_ids[draft.source_block_ids.length - 1]}`}
            </span>
          )}
          {draft.research_note && (
            <span
              className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] ${
                draft.is_note_public
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-slate-500/20 text-slate-300'
              }`}
              title={draft.is_note_public ? '批注前台公开' : '批注仅后台自己可见'}
            >
              {draft.is_note_public ? <Globe className="h-2.5 w-2.5" /> : <Lock className="h-2.5 w-2.5" />}
              {draft.is_note_public ? '公开批注' : '私密批注'}
            </span>
          )}
          <span
            className={`rounded px-1.5 py-0.5 text-[10px] ${
              draft.is_verified ? 'bg-emerald-500/15 text-emerald-300' : 'bg-amber-500/15 text-amber-300'
            }`}
          >
            {draft.is_verified ? '已核对' : '待核对'}
          </span>
          {!draft.is_visible && (
            <span className="rounded bg-slate-600/20 px-1.5 py-0.5 text-[10px] text-slate-400">已隐藏</span>
          )}
          {dirty && (
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2 py-1 text-[11px] font-medium text-white hover:bg-emerald-500 cursor-pointer"
            >
              <Save className="h-3 w-3" />
              保存
            </button>
          )}
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="rounded p-1 text-[#8B949E] hover:bg-[#1C2530] hover:text-[#E6EDF3] cursor-pointer"
          >
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* 展开编辑表单 */}
      {expanded && (
        <div className="space-y-3 border-t border-[#1D2631] bg-[#0D131A] p-4 rounded-b-xl">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>主体名称 *</span>
              <input
                value={draft.target_name}
                onChange={(e) => update('target_name', e.target.value)}
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>从属父级（枪械/干员/地图）</span>
              <input
                value={draft.parent_name ?? ''}
                onChange={(e) => update('parent_name', e.target.value || null)}
                placeholder="如 K437突击步枪"
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>跨实体联动（逗号分隔）</span>
              <input
                value={relatedText}
                onChange={(e) => {
                  setRelatedText(e.target.value)
                  setDirty(true)
                }}
                placeholder="如 露娜"
                className={inputCls}
              />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>对象类型</span>
              <select
                value={draft.target_type}
                onChange={(e) => update('target_type', e.target.value as TargetType)}
                className={inputCls}
              >
                {TARGET_TYPE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>倾向</span>
              <select
                value={draft.direction}
                onChange={(e) => update('direction', e.target.value as DirectionType)}
                className={inputCls}
              >
                {DIRECTION_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>分类</span>
              <select
                value={draft.category}
                onChange={(e) => update('category', e.target.value as CategoryType)}
                className={inputCls}
              >
                {CATEGORY_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>数值形态</span>
              <select
                value={draft.value_type}
                onChange={(e) => update('value_type', e.target.value as ValueType)}
                className={inputCls}
              >
                {VALUE_TYPE_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>重要度</span>
              <select
                value={draft.impact_level}
                onChange={(e) => update('impact_level', e.target.value as ImpactLevel)}
                className={inputCls}
              >
                {IMPACT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#8B949E]">
            <span>生效模式：</span>
            {MODE_OPTIONS.map((opt) => {
              const checked = draft.modes.includes(opt.value)
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => toggleMode(opt.value)}
                  className={`rounded-md border px-2 py-0.5 text-[11px] cursor-pointer ${
                    checked
                      ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                      : 'border-[#222D3A] bg-[#0B1016] text-[#8B949E]'
                  }`}
                >
                  {opt.label}
                </button>
              )
            })}
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <label className="space-y-1 text-[11px] text-[#8B949E] sm:col-span-2">
              <span>原文属性 / 维度 *</span>
              <input
                value={draft.attribute_raw}
                onChange={(e) => update('attribute_raw', e.target.value)}
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>改动前</span>
              <input
                value={draft.value_before ?? ''}
                onChange={(e) => update('value_before', e.target.value || null)}
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>改动后</span>
              <input
                value={draft.value_after ?? ''}
                onChange={(e) => update('value_after', e.target.value || null)}
                className={inputCls}
              />
            </label>
            <label className="space-y-1 text-[11px] text-[#8B949E]">
              <span>单位</span>
              <input
                value={draft.unit ?? ''}
                onChange={(e) => update('unit', e.target.value || null)}
                placeholder="点/倍/发/秒"
                className={inputCls}
              />
            </label>
          </div>

          <label className="block space-y-1 text-[11px] text-[#8B949E]">
            <span>一句话摘要 *</span>
            <input
              value={draft.change_summary}
              onChange={(e) => update('change_summary', e.target.value)}
              className={inputCls}
            />
          </label>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="block space-y-1 text-[11px] text-[#8B949E]">
              <span>原文摘录 *</span>
              <textarea
                rows={2}
                value={draft.raw_snippet}
                onChange={(e) => update('raw_snippet', e.target.value)}
                className={inputCls}
              />
            </label>
            <label className="block space-y-1 text-[11px] text-[#8B949E]">
              <span>官方设计意图（可选）</span>
              <textarea
                rows={2}
                value={draft.dev_intent ?? ''}
                onChange={(e) => update('dev_intent', e.target.value || null)}
                className={inputCls}
              />
            </label>
          </div>

          {/* 个人研究批注 + 逐条公开开关 */}
          <div className="rounded-lg border border-[#222D3A] bg-[#0A0F14] p-3 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-medium text-amber-300">个人研究批注（research_note）</span>
              <button
                type="button"
                onClick={() => update('is_note_public', !draft.is_note_public)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors cursor-pointer ${
                  draft.is_note_public
                    ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                    : 'border-slate-600/40 bg-slate-700/20 text-slate-300'
                }`}
              >
                {draft.is_note_public ? <Globe className="h-3 w-3" /> : <Lock className="h-3 w-3" />}
                {draft.is_note_public ? '对外公开（前台可见）' : '仅自己可见（后端不返回）'}
              </button>
            </div>
            <textarea
              rows={2}
              value={draft.research_note ?? ''}
              onChange={(e) => update('research_note', e.target.value || null)}
              placeholder="记录你对这条改动的判断或待验证点；默认私密，需手动切换公开才会在前台展示。"
              className={inputCls}
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <div className="flex items-center gap-3 text-xs">
              <label className="inline-flex items-center gap-1.5 text-[#C9D3DE] cursor-pointer">
                <input
                  type="checkbox"
                  checked={draft.is_verified}
                  onChange={(e) => update('is_verified', e.target.checked)}
                  className="accent-emerald-500"
                />
                <Check className="h-3.5 w-3.5 text-emerald-400" />
                已人工核对
              </label>
              <button
                type="button"
                onClick={() => update('is_visible', !draft.is_visible)}
                className="inline-flex items-center gap-1 rounded-md border border-[#222D3A] px-2 py-1 text-[11px] text-[#9FB0C2] hover:text-[#E6EDF3] cursor-pointer"
              >
                {draft.is_visible ? <Eye className="h-3 w-3" /> : <EyeOff className="h-3 w-3" />}
                {draft.is_visible ? '前台显示' : '前台隐藏'}
              </button>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onDelete(item.id)}
                className="inline-flex items-center gap-1 rounded-lg border border-red-500/30 bg-red-500/10 px-2.5 py-1.5 text-xs text-red-300 hover:bg-red-500/20 cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
                删除
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleSave}
                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50 cursor-pointer"
              >
                <Save className="h-3.5 w-3.5" />
                {saving ? '保存中…' : '保存条目'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
