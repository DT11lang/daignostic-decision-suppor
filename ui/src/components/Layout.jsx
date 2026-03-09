import React from 'react'
import { Outlet, Link, useLocation } from 'react-router-dom'
import { Activity, Home, FileSearch } from 'lucide-react'

export default function Layout() {
  const loc = useLocation()
  const nav = [
    { path: '/',        label: 'Home',    Icon: Home },
    { path: '/analyze', label: 'Analyze', Icon: FileSearch },
  ]

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top bar */}
      <header className="border-b border-white/10 glass sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-3 group">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[#148F77] to-[#1B4F72] flex items-center justify-center">
              <Activity size={16} className="text-white" />
            </div>
            <span className="font-display text-lg text-white">
              Ve-Lyra <span className="text-[#148F77]">DDS</span>
            </span>
          </Link>

          <nav className="flex items-center gap-1">
            {nav.map(({ path, label, Icon }) => {
              const active = loc.pathname === path
              return (
                <Link
                  key={path}
                  to={path}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm transition-all ${
                    active
                      ? 'bg-[#148F77]/20 text-[#148F77]'
                      : 'text-white/50 hover:text-white hover:bg-white/5'
                  }`}
                >
                  <Icon size={14} />
                  {label}
                </Link>
              )
            })}
          </nav>

          <div className="flex items-center gap-2">
            <span className="text-[10px] font-mono px-2 py-1 rounded border border-[#C0392B]/40 text-[#C0392B]">
              RESEARCH ONLY
            </span>
          </div>
        </div>
      </header>

      {/* Disclaimer banner */}
      <div className="bg-[#C0392B]/10 border-b border-[#C0392B]/20 text-center py-2">
        <p className="text-[11px] text-[#C0392B] font-mono">
          ⚠ NOT A MEDICAL DEVICE — FOR RESEARCH & EDUCATION ONLY — NOT FOR CLINICAL USE
        </p>
      </div>

      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
        <Outlet />
      </main>

      <footer className="border-t border-white/5 py-4 text-center">
        <p className="text-xs text-white/20 font-mono">Ve-Lyra Labs DDS v0.1.0 — Research prototype | Built by Vishwajitha</p>
      </footer>
    </div>
  )
}
