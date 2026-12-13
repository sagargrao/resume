import React, { useEffect, useState } from 'react';
import {
  Bookmark,
  BookmarkCheck,
  Download,
  Eye,
  Loader2,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';

export default function HistoryPage({ savedOnly = false, onSelectAnalysis }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getHistory(savedOnly);
      setItems(res);
    } catch (err) {
      setError(err.message || 'Failed to fetch history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [savedOnly]);

  const handleToggleSave = async (id) => {
    try {
      await api.toggleSaveAnalysis(id);
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.deleteAnalysis(id);
      setItems((prev) => prev.filter((i) => i.id !== id));
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">
          {savedOnly ? 'Saved Reports' : 'Analysis History'}
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          {savedOnly
            ? 'Bookmarked resume analysis reports stored in MySQL.'
            : 'Complete history of all resume analyses and their processing status.'}
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex h-56 items-center justify-center">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-400" />
        </div>
      ) : items.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-sm text-slate-400">
          {savedOnly ? 'No saved reports yet. Bookmark any completed report to see it here.' : 'No resume analyses found.'}
        </div>
      ) : (
        <div className="glass-card overflow-hidden rounded-2xl">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-900/50 text-xs uppercase tracking-wider text-slate-400">
                  <th className="px-5 py-3.5">Candidate / File</th>
                  <th className="px-5 py-3.5">Target Role</th>
                  <th className="px-5 py-3.5">Score</th>
                  <th className="px-5 py-3.5">Job Match</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {items.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/30">
                    <td className="px-5 py-3.5">
                      <p className="font-semibold text-white">
                        {item.candidate_name || item.original_filename}
                      </p>
                      <p className="text-xs text-slate-500">{item.original_filename}</p>
                    </td>
                    <td className="px-5 py-3.5 text-slate-300">{item.target_role}</td>
                    <td className="px-5 py-3.5 font-mono text-indigo-300">
                      {item.overall_score != null ? `${item.overall_score}/100` : '—'}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-sky-300">
                      {item.job_match_score != null ? `${item.job_match_score}%` : '—'}
                    </td>
                    <td className="px-5 py-3.5">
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
                    <td className="px-5 py-3.5">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          onClick={() => onSelectAnalysis(item.id)}
                          title="View Report"
                          className="rounded-lg bg-slate-800 p-2 text-slate-300 hover:bg-indigo-500/20 hover:text-indigo-300"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        {item.analysis_status === 'completed' && (
                          <a
                            href={api.getReportDownloadUrl(item.id)}
                            target="_blank"
                            rel="noreferrer"
                            title="Download PDF"
                            className="rounded-lg bg-slate-800 p-2 text-slate-300 hover:bg-sky-500/20 hover:text-sky-300"
                          >
                            <Download className="h-4 w-4" />
                          </a>
                        )}
                        <button
                          onClick={() => handleToggleSave(item.id)}
                          title="Toggle Save"
                          className={`rounded-lg bg-slate-800 p-2 ${
                            item.is_saved ? 'text-amber-400' : 'text-slate-400 hover:text-amber-300'
                          }`}
                        >
                          {item.is_saved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
                        </button>
                        <button
                          onClick={() => handleDelete(item.id)}
                          title="Delete Analysis"
                          className="rounded-lg bg-slate-800 p-2 text-slate-400 hover:bg-rose-500/20 hover:text-rose-300"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
