import React, { useEffect, useState } from 'react';
import { Menu } from 'lucide-react';
import { api } from './api/client';
import Sidebar from './components/Sidebar';
import LandingPage from './pages/LandingPage';
import DashboardPage from './pages/DashboardPage';
import UploadPage from './pages/UploadPage';
import AnalysisResultsPage from './pages/AnalysisResultsPage';
import HistoryPage from './pages/HistoryPage';
import SettingsPage from './pages/SettingsPage';
import HelpPage from './pages/HelpPage';
import ModelDashboardPage from './pages/ModelDashboardPage';

export default function App() {
  const [page, setPage] = useState('landing');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState(null);
  const [health, setHealth] = useState(null);

  const refreshHealth = () => {
    api.getHealth().then(setHealth).catch(() => {});
  };

  useEffect(() => {
    refreshHealth();
  }, []);

  const handleNavigate = (targetPage) => {
    setPage(targetPage);
    setMobileMenuOpen(false);
  };

  const handleOpenAnalysis = (analysisId) => {
    setSelectedAnalysisId(analysisId);
    setPage('results');
    setMobileMenuOpen(false);
  };

  if (page === 'landing') {
    return <LandingPage onNavigate={handleNavigate} />;
  }

  return (
    <div className="min-h-screen bg-[#080D18] text-slate-100">
      {/* Desktop Sidebar */}
      <div className="hidden lg:block">
        <Sidebar
          activePage={page}
          onNavigate={handleNavigate}
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((c) => !c)}
          health={health}
        />
      </div>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="fixed inset-0 bg-black/60" onClick={() => setMobileMenuOpen(false)} />
          <div className="relative z-50">
            <Sidebar
              activePage={page}
              onNavigate={handleNavigate}
              collapsed={false}
              onToggleCollapse={() => setMobileMenuOpen(false)}
              health={health}
            />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className={`transition-all duration-300 ${collapsed ? 'lg:pl-20' : 'lg:pl-64'}`}>
        {/* Mobile Header */}
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-800/80 bg-[#080D18]/90 px-4 backdrop-blur-xl lg:hidden">
          <button
            onClick={() => setMobileMenuOpen(true)}
            className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold text-white">
            Resume<span className="text-sky-400">AI</span>
          </span>
          <div className="w-9" />
        </header>

        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          {page === 'dashboard' && (
            <DashboardPage onNavigate={handleNavigate} onSelectAnalysis={handleOpenAnalysis} />
          )}
          {page === 'upload' && <UploadPage onAnalysisComplete={handleOpenAnalysis} />}
          {page === 'results' && <AnalysisResultsPage analysisId={selectedAnalysisId} />}
          {page === 'history' && <HistoryPage savedOnly={false} onSelectAnalysis={handleOpenAnalysis} />}
          {page === 'saved' && <HistoryPage savedOnly={true} onSelectAnalysis={handleOpenAnalysis} />}
          {page === 'ml-models' && <ModelDashboardPage />}
          {page === 'ai-config' && <SettingsPage mode="ai-config" onHealthRefresh={refreshHealth} />}
          {page === 'settings' && <SettingsPage mode="profile" onHealthRefresh={refreshHealth} />}
          {page === 'help' && <HelpPage />}
        </main>
      </div>
    </div>
  );
}
