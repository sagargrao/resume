import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Award,
  BookmarkCheck,
  FileCheck2,
  FileUp,
  Loader2,
  RefreshCw,
  Target,
  TrendingUp,
} from 'lucide-react';
import { api } from '../api/client';

const PIE_COLORS = ['#6366F1', '#38BDF8', '#10B981', '#F59E0B', '#EC4899'];

export default function DashboardPage({ onNavigate, onSelectAnalysis }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadStats = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await api.getDashboardStats();
      setStats(data);
    } catch (err) {
      setError(err.message || 'Failed to load dashboard statistics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStats();
  }, []);

  if (loading) {
    return (
      <div className="flex h-72 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-400" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="glass-card rounded-2xl p-6 text-center">
        <p className="text-sm text-rose-300">{error}</p>
        <button
          onClick={loadStats}
          className="mt-4 inline-flex items-center gap-2 rounded-xl bg-indigo-500/20 px-4 py-2 text-sm font-medium text-indigo-300 hover:bg-indigo-500/30"
        >
          <RefreshCw className="h-4 w-4" /> Retry
        </button>
      </div>
    );
  }

  const cards = [
    {
      label: 'Total Resumes Analyzed',
      value: stats?.total_resumes_analyzed ?? 0,
      icon: FileCheck2,
      accent: 'text-indigo-400 bg-indigo-500/15',
    },
    {
      label: 'Average Resume Score',
      value: `${stats?.average_resume_score ?? 0} / 100`,
      icon: Award,
      accent: 'text-sky-400 bg-sky-500/15',
    },
    {
      label: 'Avg Job Match Score',
      value: `${stats?.average_job_match_score ?? 0}%`,
      icon: Target,
      accent: 'text-emerald-400 bg-emerald-500/15',
    },
    {
      label: 'Saved Reports',
      value: stats?.saved_reports_count ?? 0,
      icon: BookmarkCheck,
      accent: 'text-amber-400 bg-amber-500/15',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-white">Analytics Overview</h1>
          <p className="mt-1 text-sm text-slate-400">
            Live metrics aggregated from MySQL across all completed resume evaluations.
          </p>
        </div>
        <button
          onClick={() => onNavigate('upload')}
          className="gradient-border-btn inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold text-white shadow-glow transition hover:opacity-95"
        >
          <FileUp className="h-4 w-4" />
          Quick Upload Resume
        </button>
      </div>

      {/* Stat Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="glass-card rounded-2xl p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                  {card.label}
                </span>
                <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.accent}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-2xl font-extrabold text-white">{card.value}</p>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Role Distribution */}
        <div className="glass-card rounded-2xl p-6">
          <div className="mb-4 flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-sky-400" />
            <h2 className="text-base font-semibold text-white">Job-Role Distribution</h2>
          </div>
          {stats?.role_distribution?.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={stats.role_distribution}
                    dataKey="count"
                    nameKey="role"
                    cx="50%"
                    cy="50%"
                    outerRadius={88}
                    innerRadius={48}
                    paddingAngle={4}
                  >
                    {stats.role_distribution.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#111827',
                      borderColor: '#334155',
                      borderRadius: '0.75rem',
                      color: '#F1F5F9',
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center text-sm text-slate-500">
              No completed analyses yet. Upload a resume to populate role analytics.
            </div>
          )}
        </div>

        {/* Top Detected Skills */}
        <div className="glass-card rounded-2xl p-6">
          <div className="mb-4 flex items-center gap-2">
            <Award className="h-4 w-4 text-indigo-400" />
            <h2 className="text-base font-semibold text-white">Top Detected Skills</h2>
          </div>
          {stats?.top_skills?.length > 0 ? (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.top_skills} margin={{ top: 8, right: 12, left: -16, bottom: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
                  <XAxis dataKey="skill" tick={{ fill: '#94A3B8', fontSize: 11 }} interval={0} angle={-20} textAnchor="end" />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 11 }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#111827',
                      borderColor: '#334155',
                      borderRadius: '0.75rem',
                      color: '#F1F5F9',
                    }}
                  />
                  <Bar dataKey="count" fill="#6366F1" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-64 items-center justify-center text-sm text-slate-500">
              Skill frequency chart will appear after your first resume analysis.
            </div>
          )}
        </div>
      </div>

      {/* Recent Analysis History */}
      <div className="glass-card rounded-2xl p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-white">Recent Analysis History</h2>
          <button
            onClick={() => onNavigate('history')}
            className="text-xs font-semibold text-sky-400 hover:text-sky-300"
          >
            View All →
          </button>
        </div>

        {stats?.recent_analyses?.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs uppercase tracking-wider text-slate-400">
                  <th className="pb-3 pr-4">Resume</th>
                  <th className="pb-3 pr-4">Target Role</th>
                  <th className="pb-3 pr-4">Score</th>
                  <th className="pb-3 pr-4">Job Match</th>
                  <th className="pb-3 pr-4">Status</th>
                  <th className="pb-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {stats.recent_analyses.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/30">
                    <td className="py-3 pr-4 font-medium text-white">
                      {item.candidate_name || item.original_filename}
                    </td>
                    <td className="py-3 pr-4 text-slate-300">{item.target_role}</td>
                    <td className="py-3 pr-4 font-mono text-indigo-300">
                      {item.overall_score != null ? `${item.overall_score}/100` : '—'}
                    </td>
                    <td className="py-3 pr-4 font-mono text-sky-300">
                      {item.job_match_score != null ? `${item.job_match_score}%` : '—'}
                    </td>
                    <td className="py-3 pr-4">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          item.analysis_status === 'completed'
                            ? 'bg-emerald-500/15 text-emerald-400'
                            : item.analysis_status === 'failed'
                            ? 'bg-rose-500/15 text-rose-400'
                            : 'bg-sky-500/15 text-sky-400'
                        }`}
                      >
                        {item.analysis_status}
                      </span>
                    </td>
                    <td className="py-3 text-right">
                      <button
                        onClick={() => onSelectAnalysis(item.id)}
                        className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-indigo-500/20 hover:text-indigo-300"
                      >
                        Open Report
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-slate-500">No analyses recorded yet.</p>
        )}
      </div>
    </div>
  );
}
