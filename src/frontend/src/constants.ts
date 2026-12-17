import type {
  CategoryType,
  DirectionType,
  ImpactLevel,
  ModeType,
  PatchStatus,
  PatchType,
  ReleaseStage,
  TargetType,
  ValueType,
} from './types'

export const MODE_OPTIONS: { value: ModeType; label: string }[] = [
  { value: 'hazard', label: '烽火地带' },
  { value: 'warfare', label: '全面战场' },
  { value: 'black_tide', label: '黑潮爆破' },
  { value: 'all', label: '全模式' },
]

export const MODE_LABEL: Record<ModeType, string> = {
  hazard: '烽火地带',
  warfare: '全面战场',
  black_tide: '黑潮爆破',
  all: '全模式',
}

export const TARGET_TYPE_OPTIONS: { value: TargetType; label: string }[] = [
  { value: 'weapon', label: '武器' },
  { value: 'attachment', label: '配件' },
  { value: 'ammo', label: '弹药' },
  { value: 'armor', label: '护甲' },
  { value: 'collectible', label: '收集品' },
  { value: 'operator', label: '干员' },
  { value: 'map', label: '地图' },
  { value: 'system', label: '系统机制' },
  { value: 'ai_npc', label: 'AI / 首领' },
  { value: 'other', label: '其他' },
]

export const TARGET_TYPE_LABEL: Record<TargetType, string> = Object.fromEntries(
  TARGET_TYPE_OPTIONS.map((o) => [o.value, o.label]),
) as Record<TargetType, string>

export const DIRECTION_META: Record<
  DirectionType,
  { label: string; arrow: string; badgeClass: string; barColor: string; textClass: string }
> = {
  buff: {
    label: '加强',
    arrow: '↑',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    barColor: '#10B981',
    textClass: 'text-emerald-400',
  },
  nerf: {
    label: '削弱',
    arrow: '↓',
    badgeClass: 'bg-red-500/15 text-red-300 border-red-500/30',
    barColor: '#EF4444',
    textClass: 'text-red-400',
  },
  adjust: {
    label: '平调',
    arrow: '↔',
    badgeClass: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    barColor: '#F59E0B',
    textClass: 'text-amber-400',
  },
  rework: {
    label: '重做',
    arrow: '↻',
    badgeClass: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
    barColor: '#8B5CF6',
    textClass: 'text-violet-400',
  },
  new: {
    label: '新增',
    arrow: '+',
    badgeClass: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
    barColor: '#0EA5E9',
    textClass: 'text-sky-400',
  },
  fix: {
    label: '修复',
    arrow: '✓',
    badgeClass: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
    barColor: '#64748B',
    textClass: 'text-slate-400',
  },
}

export const DIRECTION_OPTIONS = (Object.keys(DIRECTION_META) as DirectionType[]).map((value) => ({
  value,
  label: `${DIRECTION_META[value].arrow} ${DIRECTION_META[value].label}`,
}))

export const CATEGORY_OPTIONS: { value: CategoryType; label: string }[] = [
  { value: 'content', label: '新增内容' },
  { value: 'balance', label: '平衡调整' },
  { value: 'mechanism', label: '机制改动' },
  { value: 'bugfix', label: 'Bug 修复' },
  { value: 'event', label: '活动（默认隐藏）' },
]

export const PUBLIC_CATEGORY_OPTIONS: { value: CategoryType; label: string }[] = [
  { value: 'content', label: '✨ 新增内容' },
  { value: 'balance', label: '平衡调整' },
  { value: 'mechanism', label: '机制改动' },
  { value: 'bugfix', label: 'Bug 修复' },
]

export const RELEASE_STAGE_META: Record<ReleaseStage, { label: string; shortDesc: string; badgeClass: string }> = {
  upcoming: {
    label: '下版本预告',
    shortDesc: '即将进行的调整与新增',
    badgeClass: 'bg-sky-500/15 text-sky-300 border-sky-500/35',
  },
  current: {
    label: '当前版本',
    shortDesc: '相对上一版本的更新内容',
    badgeClass: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
  },
  archive: {
    label: '历史归档',
    shortDesc: '更早版本，仅在版本档案页展示',
    badgeClass: 'bg-slate-500/15 text-slate-400 border-slate-500/30',
  },
}

export const RELEASE_STAGE_OPTIONS: { value: ReleaseStage; label: string }[] = [
  { value: 'upcoming', label: '下版本预告（首页显示）' },
  { value: 'current', label: '当前版本（首页显示）' },
  { value: 'archive', label: '历史归档（仅档案页显示）' },
]

export function isHomepageOnlyUrl(raw: string | null | undefined): boolean {
  if (!raw || !raw.trim()) return false
  try {
    const u = new URL(raw.trim())
    const p = u.pathname.replace(/\/+$/, '')
    return p === '' || p === '/index.shtml' || p === '/index.html'
  } catch {
    return false
  }
}

export const VALUE_TYPE_OPTIONS: { value: ValueType; label: string }[] = [
  { value: 'exact', label: '精确数值' },
  { value: 'multi_stage', label: '多段数值' },
  { value: 'qualitative', label: '定性描述' },
  { value: 'mechanic', label: '机制变更' },
]

export const IMPACT_OPTIONS: { value: ImpactLevel; label: string }[] = [
  { value: 'high', label: '高重要度' },
  { value: 'mid', label: '中重要度' },
  { value: 'low', label: '低重要度' },
]

export const PATCH_TYPE_LABEL: Record<PatchType, string> = {
  season: '赛季大更',
  mid_season: '季中调整',
  balance_special: '专项平衡',
  hotfix: '热更维护',
  other: '其他更新',
}

export const PATCH_TYPE_OPTIONS: { value: PatchType; label: string }[] = (
  Object.keys(PATCH_TYPE_LABEL) as PatchType[]
).map((value) => ({ value, label: PATCH_TYPE_LABEL[value] }))

export const STATUS_META: Record<PatchStatus, { label: string; className: string }> = {
  draft: { label: '草稿', className: 'bg-amber-500/15 text-amber-300 border-amber-500/30' },
  published: { label: '已发布', className: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' },
  archived: { label: '已归档', className: 'bg-slate-500/15 text-slate-400 border-slate-500/30' },
}

export function formatDelta(delta: number | null, unit: string | null): string | null {
  if (delta === null || Number.isNaN(delta)) return null
  const sign = delta > 0 ? '+' : ''
  const num = Number.isInteger(delta) ? String(delta) : delta.toFixed(2).replace(/\.?0+$/, '')
  return `${sign}${num}${unit ? ` ${unit}` : ''}`
}

export function formatModes(modes: ModeType[]): string {
  if (modes.includes('all')) return '全模式'
  if (modes.length === 2 && modes.includes('hazard') && modes.includes('warfare')) return '双模式'
  return modes.map((m) => MODE_LABEL[m] ?? m).join(' / ')
}

export function formatSeasonTag(seasonCode: string | null, seasonName: string | null): string | null {
  if (!seasonCode && !seasonName) return null
  if (seasonCode && seasonName) return `${seasonCode}「${seasonName}」`
  return seasonCode || seasonName
}
