import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Archive, Compass, Eye, Flame, ShieldCheck } from 'lucide-react'
import { IS_STATIC_MODE } from '../api'
import { RoadmapModal } from './RoadmapModal'

export function Navbar() {
  const { pathname } = useLocation()
  const [roadmapOpen, setRoadmapOpen] = useState(false)

  const navItemClass = (active: boolean) =>
    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
      active
        ? 'bg-[#1A2430] text-[#E6EDF3] border border-[#2C3A4B]'
        : 'text-[#8B949E] hover:text-[#E6EDF3] hover:bg-[#141C25] border border-transparent'
    }`

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-[#1D2631] bg-[#0B0F14]/85 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          <div className="flex items-center gap-4 sm:gap-6">
            <Link to="/" className="flex items-center gap-2.5 group">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-emerald-500/40 bg-emerald-500/10 text-emerald-400 transition-colors group-hover:bg-emerald-500/20">
                <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2">
                  <path d="M12 4L20 19H4L12 4Z" strokeLinejoin="round" />
                  <path d="M12 10.5L15 16H9L12 10.5Z" fill="currentColor" stroke="none" />
                </svg>
              </div>
              <div className="flex items-baseline gap-2">
                <span className="text-[15px] font-semibold tracking-tight text-[#E6EDF3]">DeltaBrief</span>
                <span className="hidden text-[11px] font-mono text-[#6F8296] sm:inline">洲际简报 · v0.1</span>
              </div>
            </Link>

            <nav className="flex items-center gap-1">
              <Link to="/" className={navItemClass(pathname === '/')}>
                <Flame className="h-3.5 w-3.5 text-emerald-400" />
                <span>改动情报</span>
              </Link>
              <Link to="/patches" className={navItemClass(pathname.startsWith('/patches'))}>
                <Archive className="h-3.5 w-3.5" />
                <span>版本档案</span>
              </Link>
            </nav>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setRoadmapOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-transparent px-2.5 py-1.5 text-xs font-medium text-[#8B949E] hover:bg-[#141C25] hover:text-[#E6EDF3] transition-colors cursor-pointer"
            >
              <Compass className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">路线图</span>
            </button>
            {IS_STATIC_MODE ? (
              <span className="inline-flex items-center gap-1 rounded-lg border border-sky-500/25 bg-sky-500/10 px-2.5 py-1.5 text-[11px] font-medium text-sky-300">
                <Eye className="h-3 w-3" />
                只读版
              </span>
            ) : (
              <Link to="/admin" className={navItemClass(pathname.startsWith('/admin'))}>
                <ShieldCheck className="h-3.5 w-3.5" />
                <span className="hidden sm:inline text-xs">管理台</span>
              </Link>
            )}
          </div>
        </div>
      </header>

      <RoadmapModal open={roadmapOpen} onClose={() => setRoadmapOpen(false)} />
    </>
  )
}
