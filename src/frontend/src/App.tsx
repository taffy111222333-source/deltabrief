import { BrowserRouter, HashRouter, Route, Routes } from 'react-router-dom'
import { IS_STATIC_MODE } from './api'
import { Navbar } from './components/Navbar'
import { AdminPage } from './pages/AdminPage'
import { HomePage } from './pages/HomePage'
import { PatchDetailPage } from './pages/PatchDetailPage'
import { PatchesPage } from './pages/PatchesPage'

export function App() {
  // 静态只读托管（如 GitHub Pages / Cloudflare Pages）使用 HashRouter，避免刷新子页面出现 404
  const Router = IS_STATIC_MODE ? HashRouter : BrowserRouter

  return (
    <Router>
      <div className="min-h-screen bg-[#0B0F14] bg-tactical-grid text-[#E6EDF3] flex flex-col">
        <Navbar />
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/patches" element={<PatchesPage />} />
            <Route path="/patches/:id" element={<PatchDetailPage />} />
            <Route path="/admin" element={<AdminPage />} />
          </Routes>
        </main>
        <footer className="border-t border-[#18202A] py-4 text-center text-[11px] text-[#5C6E82]">
          DeltaBrief（洲际简报）v0.1 · 《三角洲行动》结构化更新情报站
          {IS_STATIC_MODE ? ' · 静态只读快照版（数据已脱敏）' : ' · 非官方社区工具'}
        </footer>
      </div>
    </Router>
  )
}

export default App
