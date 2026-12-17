export type ModeType = 'hazard' | 'warfare' | 'black_tide' | 'all'
export type TargetType =
  | 'weapon'
  | 'attachment'
  | 'ammo'
  | 'armor'
  | 'collectible'
  | 'operator'
  | 'map'
  | 'system'
  | 'ai_npc'
  | 'other'
export type CategoryType = 'balance' | 'mechanism' | 'bugfix' | 'content' | 'event'
export type ValueType = 'exact' | 'multi_stage' | 'qualitative' | 'mechanic'
export type DirectionType = 'buff' | 'nerf' | 'adjust' | 'rework' | 'new' | 'fix'
export type ImpactLevel = 'low' | 'mid' | 'high'
export type PatchType = 'season' | 'mid_season' | 'balance_special' | 'hotfix' | 'other'
export type ReleaseStage = 'upcoming' | 'current' | 'archive'
export type PatchStatus = 'draft' | 'published' | 'archived'
export type ServerType = 'cn' | 'global'

export interface DirectionCounts {
  buff: number
  nerf: number
  adjust: number
  rework: number
  new: number
  fix: number
  total: number
}

export interface PatchListItem {
  id: string
  game_code: string
  server: ServerType
  season_code: string | null
  season_name: string | null
  patch_type: PatchType
  release_stage: ReleaseStage
  title: string
  patch_date: string
  source_url: string | null
  summary: string | null
  status: PatchStatus
  counts: DirectionCounts
  created_at: string
  updated_at: string
}

export interface PatchDetail extends PatchListItem {
  raw_content: string
}

export interface PatchBrief {
  id: string
  title: string
  patch_date: string
  season_code: string | null
  season_name: string | null
  patch_type: PatchType
  release_stage: ReleaseStage
  source_url: string | null
}

export interface ChangeItemPublic {
  id: string
  patch_id: string
  sort_order: number
  category: CategoryType
  modes: ModeType[]
  target_type: TargetType
  parent_name: string | null
  target_name: string
  related_names: string[]
  attribute_raw: string
  attribute_std: string | null
  value_type: ValueType
  value_before: string | null
  value_after: string | null
  unit: string | null
  value_before_num: number | null
  value_after_num: number | null
  delta_num: number | null
  direction: DirectionType
  impact_level: ImpactLevel
  change_summary: string
  dev_intent: string | null
  raw_snippet: string
  research_note: string | null
  has_public_note: boolean
  patch: PatchBrief
  created_at: string
  updated_at: string
}

export interface ChangeItemAdmin {
  id: string
  patch_id: string
  sort_order: number
  category: CategoryType
  modes: ModeType[]
  target_type: TargetType
  parent_name: string | null
  target_name: string
  related_names: string[]
  attribute_raw: string
  attribute_std: string | null
  value_type: ValueType
  value_before: string | null
  value_after: string | null
  unit: string | null
  value_before_num: number | null
  value_after_num: number | null
  delta_num: number | null
  direction: DirectionType
  impact_level: ImpactLevel
  change_summary: string
  dev_intent: string | null
  raw_snippet: string
  source_block_ids: string[]
  research_note: string | null
  is_note_public: boolean
  is_verified: boolean
  is_visible: boolean
  created_at: string
  updated_at: string
}

export interface PaginatedChanges {
  items: ChangeItemPublic[]
  total: number
  page: number
  page_size: number
}

export interface ParseJob {
  id: string
  patch_id: string
  model_name: string
  prompt_version: string
  status: string
  parsed_count: number
  prompt_tokens: number
  output_tokens: number
  latency_ms: number
  coverage_ratio: number | null
  missing_count: number
  warning_count: number
  error_message: string | null
  created_at: string
}

export interface FetchUrlResult {
  title: string
  patch_date: string | null
  raw_content: string
  source_url: string
  image_count: number
  line_count: number
  char_count: number
  provider: string
  warnings: string[]
}

export interface EntityWarning {
  block_id: string
  missing_tokens: string[]
  reason: string
  snippet: string
}

export interface AuditBlock {
  id: string
  line_no: number
  text: string
  kind: 'heading' | 'bullet' | 'text' | 'image' | 'boilerplate'
  level: number
  heading_path: string[]
  parent_bullet: string | null
  inferred_mode: string | null
  status: 'covered' | 'ignored' | 'missing' | 'heading' | 'image' | 'boilerplate'
  reason: string | null
  change_item_ids: string[]
  warnings: string[]
}

export interface AuditReport {
  total_blocks: number
  substantive_blocks: number
  covered_count: number
  ignored_count: number
  missing_count: number
  warning_count: number
  coverage_ratio: number
  covered_block_ids: string[]
  ignored_blocks: { block_id: string; reason: string }[]
  missing_block_ids: string[]
  entity_warnings: EntityWarning[]
  blocks: AuditBlock[]
}

export interface ParseResponse {
  job: ParseJob
  summary: string | null
  items: ChangeItemAdmin[]
  audit: AuditReport | null
}
