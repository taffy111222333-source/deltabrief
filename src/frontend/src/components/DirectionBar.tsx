import type { DirectionCounts, DirectionType } from '../types'
import { DIRECTION_META } from '../constants'

const ORDER: DirectionType[] = ['buff', 'nerf', 'adjust', 'rework', 'new', 'fix']

export function DirectionBar({ counts, compact = false }: { counts: DirectionCounts; compact?: boolean }) {
  if (counts.total === 0) {
    return <div className="h-1.5 w-full rounded-full bg-[#1C2530]" />
  }

  return (
    <div className="space-y-2">
      <div className={`flex w-full overflow-hidden rounded-full bg-[#1C2530] ${compact ? 'h-1.5' : 'h-2'}`}>
        {ORDER.map((dir) => {
          const val = counts[dir]
          if (!val) return null
          const pct = (val / counts.total) * 100
          return (
            <div
              key={dir}
              style={{ width: `${pct}%`, backgroundColor: DIRECTION_META[dir].barColor }}
              title={`${DIRECTION_META[dir].label}: ${val}`}
            />
          )
        })}
      </div>
      {!compact && (
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
          {ORDER.map((dir) => {
            const val = counts[dir]
            if (!val) return null
            const meta = DIRECTION_META[dir]
            return (
              <span key={dir} className={`inline-flex items-center gap-1 font-mono ${meta.textClass}`}>
                <span>{meta.arrow}</span>
                <span>{meta.label}</span>
                <span className="font-semibold">{val}</span>
              </span>
            )
          })}
          <span className="ml-auto font-mono text-[#8B949E]">共 {counts.total} 条</span>
        </div>
      )}
    </div>
  )
}
