import React from 'react';
import {
  BookmarkCheck,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileUp,
  HelpCircle,
  History,
  Home,
  LayoutDashboard,
  Sparkles,
  UserCog,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Analyze Resume', icon: FileUp },
  { id: 'history', label: 'Analysis History', icon: History },
  { id: 'saved', label: 'Saved Reports', icon: BookmarkCheck },
  { id: 'ml-models', label: 'ML Model Metrics', icon: Cpu },
  { id: 'ai-config', label: 'AI Model Config', icon: Sparkles },
  { id: 'settings', label: 'Profile & Settings', icon: UserCog },
  { id: 'help', label: 'Help & Project Info', icon: HelpCircle },
];

export default function Sidebar({
  activePage,
  onNavigate,
  collapsed,
  onToggleCollapse,
  health,
}) {
  return (
    <aside
      className={`fixed inset-y-0 left-0 z-30 flex flex-col border-r border-slate-800/80 bg-[#0B1120]/95 backdrop-blur-xl transition-all duration-300 ${
        collapsed ? 'w-20' : 'w-64'
      }`}
    >
      {/* Brand Header */}
      <div className="flex h-16 items-center justify-between border-b border-slate-800/80 px-4">
        <button
          onClick={() => onNavigate('landing')}
          className="flex items-center gap-3 text-left focus:outline-none"
          title="Back to Landing Page"
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-sky-400 shadow-glow">
            <Sparkles className="h-5 w-5 text-white" />
          </div>
          {!collapsed && (
            <div>
              <span className="block text-base font-bold tracking-tight text-white">
                Resume<span className="text-sky-400">AI</span>
              </span>
              <span className="block text-[10px] font-medium uppercase tracking-wider text-slate-400">
                Analyzer Agent
              </span>
            </div>
          )}
        </button>
        <button
          onClick={onToggleCollapse}
          className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800 hover:text-white"
          aria-label="Toggle sidebar"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1.5 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onNavigate(item.id)}
              title={collapsed ? item.label : undefined}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all ${
                active
                  ? 'bg-indigo-500/15 text-indigo-300 ring-1 ring-indigo-500/30'
                  : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-100'
              }`}
            >
              <Icon
                className={`h-5 w-5 shrink-0 transition-colors ${
                  active ? 'text-indigo-400' : 'text-slate-400 group-hover:text-slate-200'
                }`}
              />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </button>
          );
        })}
      </nav>

      {/* Bottom Status & Landing Link */}
      <div className="border-t border-slate-800/80 p-3 space-y-2">
        {!collapsed && health && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">MySQL</span>
              <span
                className={`inline-flex items-center gap-1.5 font-medium ${
                  health.database?.connected ? 'text-emerald-400' : 'text-rose-400'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.database?.connected ? 'bg-emerald-400' : 'bg-rose-400'
                  }`}
                />
                {health.database?.connected ? 'Connected' : 'Offline'}
              </span>
            </div>
            <div className="mt-1.5 flex items-center justify-between">
              <span className="text-slate-400">ML Model</span>
              <span
                className={`inline-flex items-center gap-1.5 font-medium ${
                  health.ml_model?.classifier_ready ? 'text-emerald-400' : 'text-amber-400'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.ml_model?.classifier_ready ? 'bg-emerald-400' : 'bg-amber-400'
                  }`}
                />
                {health.ml_model?.classifier_ready ? health.ml_model.model_version || 'Ready' : 'Not Trained'}
              </span>
            </div>
            <div className="mt-1.5 flex items-center justify-between">
              <span className="text-slate-400">AI Agent</span>
              <span
                className={`inline-flex items-center gap-1.5 font-medium ${
                  health.ai_provider?.available ? 'text-sky-400' : 'text-amber-400'
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    health.ai_provider?.available ? 'bg-sky-400' : 'bg-amber-400'
                  }`}
                />
                {health.ai_provider?.provider || 'unconfigured'}
              </span>
            </div>
          </div>
        )}
        <button
          onClick={() => onNavigate('landing')}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2 text-xs font-medium text-slate-400 transition hover:bg-slate-800/60 hover:text-white"
        >
          <Home className="h-4 w-4 shrink-0" />
          {!collapsed && <span>Landing Page</span>}
        </button>
      </div>
    </aside>
  );
}
