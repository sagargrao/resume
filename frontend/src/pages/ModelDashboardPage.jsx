import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Award, CheckCircle2, Cpu, Database, GitCompare, Loader2, ShieldCheck } from 'lucide-react';
import { api } from '../api/client';

function EvaluationSection({ title, badge, badgeColor, report }) {
  if (!report) {
    return (
      <div className="glass-card rounded-2xl p-6 text-sm text-slate-400">
        {title}: Evaluation report not generated yet.
      </div>
    );
  }

  const comparison = report.model_comparison || {};
  const perClass = Object.entries(report.per_class_report || {}).map(([cls, vals]) => ({
    category: cls,
    f1: Math.round(vals.f1_score * 1000) / 10,
    precision: vals.precision,
    recall: vals.recall,
    support: vals.support,
  }));
  const cm = report.confusion_matrix || [];
  const labels = report.labels || [];
  const sem = report.semantic_matching_evaluation || {};

  return (
    <div className="space-y-6">
      <div className="glass-card rounded-2xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-white">{title}</h2>
            <p className="text-xs text-slate-400">
              Source: <span className="font-mono text-sky-300">{report.dataset_source}</span> • Version:{' '}
              <span className="font-mono text-indigo-300">{report.model_version}</span> • Trained:{' '}
              {report.trained_at ? new Date(report.trained_at).toLocaleString() : '—'}
            </p>
          </div>
          <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${badgeColor}`}>
            {badge}
          </span>
        </div>

        {/* Key Metadata & Leakage Checks */}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
            <span className="text-[11px] uppercase tracking-wider text-slate-400">Dataset Split (Train / Val / Test)</span>
            <p className="mt-1 font-mono text-base font-bold text-white">
              {report.train_samples} / {report.val_samples} / {report.test_samples}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-500">{report.split_strategy || 'Stratified'}</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
            <span className="text-[11px] uppercase tracking-wider text-slate-400">Leakage &amp; Deduplication</span>
            <p className="mt-1 flex items-center gap-1.5 text-base font-bold text-emerald-400">
              <ShieldCheck className="h-4 w-4" />
              Overlap: {report.leakage_overlap_count ?? 0}
            </p>
            <p className="mt-0.5 text-[11px] text-slate-500">
              Near-dups removed: {report.near_duplicates_removed ?? 0}
            </p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
            <span className="text-[11px] uppercase tracking-wider text-slate-400">Selected Model</span>
            <p className="mt-1 text-base font-bold text-indigo-300">{report.model_name}</p>
            <p className="mt-0.5 text-[11px] text-slate-500">Selected via validation Macro-F1</p>
          </div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
            <span className="text-[11px] uppercase tracking-wider text-slate-400">Held-Out Test Metrics</span>
            <p className="mt-1 font-mono text-base font-bold text-sky-400">
              Acc {(report.accuracy * 100).toFixed(1)}% • F1 {(report.f1_macro * 100).toFixed(1)}%
            </p>
            <p className="mt-0.5 text-[11px] text-slate-500">
              Prec {(report.precision_macro * 100).toFixed(1)}% • Rec {(report.recall_macro * 100).toFixed(1)}%
            </p>
          </div>
        </div>

        {/* 3-Algorithm Cross-Validation Comparison */}
        {Object.keys(comparison).length > 0 && (
          <div>
            <h3 className="mb-2.5 flex items-center gap-2 text-sm font-semibold text-white">
              <GitCompare className="h-4 w-4 text-sky-400" />
              Algorithm Comparison (Training CV &amp; Validation Set)
            </h3>
            <div className="overflow-x-auto rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-900/60 uppercase tracking-wider text-slate-400">
                    <th className="px-4 py-2.5">Algorithm</th>
                    <th className="px-4 py-2.5">CV F1-Macro (Mean ± Std)</th>
                    <th className="px-4 py-2.5">Validation F1-Macro</th>
                    <th className="px-4 py-2.5">Validation Accuracy</th>
                    <th className="px-4 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {Object.entries(comparison).map(([alg, metrics]) => {
                    const isSelected = alg === report.model_name;
                    return (
                      <tr key={alg} className={isSelected ? 'bg-indigo-500/10' : ''}>
                        <td className="px-4 py-2.5 font-semibold text-white">{alg}</td>
                        <td className="px-4 py-2.5 font-mono text-slate-300">
                          {(metrics.cv_f1_macro_mean * 100).toFixed(2)}% ± {(metrics.cv_f1_macro_std * 100).toFixed(2)}%
                        </td>
                        <td className="px-4 py-2.5 font-mono text-sky-300">
                          {(metrics.val_f1_macro * 100).toFixed(2)}%
                        </td>
                        <td className="px-4 py-2.5 font-mono text-slate-300">
                          {(metrics.val_accuracy * 100).toFixed(2)}%
                        </td>
                        <td className="px-4 py-2.5">
                          {isSelected ? (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-400">
                              <CheckCircle2 className="h-3 w-3" /> Selected
                            </span>
                          ) : (
                            <span className="text-slate-500">Compared</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Per-Category F1 Chart & Confusion Matrix */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
            <Award className="h-4 w-4 text-indigo-400" />
            Per-Category Test F1-Score (%)
          </h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={perClass} layout="vertical" margin={{ left: 30, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis type="category" dataKey="category" width={140} tick={{ fill: '#CBD5E1', fontSize: 10 }} />
                <Tooltip
                  formatter={(v) => [`${v}%`, 'F1-Score']}
                  contentStyle={{ backgroundColor: '#111827', borderColor: '#334155', borderRadius: '0.75rem' }}
                />
                <Bar dataKey="f1" fill="#6366F1" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
            <Database className="h-4 w-4 text-sky-400" />
            Held-Out Test Confusion Matrix
          </h3>
          {cm.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-center font-mono text-[10px]">
                <thead>
                  <tr>
                    <th className="p-1 text-left text-slate-500">True \ Pred</th>
                    {labels.map((l) => (
                      <th key={l} className="p-1 text-slate-400" title={l}>
                        {l.slice(0, 4)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {cm.map((row, i) => (
                    <tr key={i}>
                      <td className="p-1 text-left text-slate-400" title={labels[i]}>
                        {(labels[i] || '').slice(0, 8)}
                      </td>
                      {row.map((val, j) => (
                        <td
                          key={j}
                          className={`border border-slate-800/70 p-1 ${
                            i === j && val > 0
                              ? 'bg-indigo-500/30 font-bold text-white'
                              : val > 0
                              ? 'bg-rose-500/20 text-rose-300'
                              : 'text-slate-600'
                          }`}
                        >
                          {val}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-xs text-slate-500">No confusion matrix data.</p>
          )}
        </div>
      </div>

      {/* Semantic Matcher Evaluation */}
      {sem.evaluated && (
        <div className="glass-card rounded-2xl p-5">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
            <Cpu className="h-4 w-4 text-emerald-400" />
            Pretrained Semantic Matching Evaluation ({sem.embedding_model})
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Evaluated on <span className="font-mono text-sky-300">{sem.pairs_source}</span> ({sem.total_pairs_evaluated} labelled pairs) —{' '}
            {sem.is_synthetic_pairs ? 'Synthetic Demo Pairs' : 'Real-World Labelled Pairs (Apache-2.0)'}.
          </p>
          <div className="mt-3 grid gap-3 text-xs sm:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3">
              <span className="text-slate-400">Mean Positive Similarity</span>
              <p className="mt-1 font-mono text-base font-bold text-emerald-400">{sem.mean_positive_similarity}%</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3">
              <span className="text-slate-400">Mean Negative Similarity</span>
              <p className="mt-1 font-mono text-base font-bold text-rose-300">{sem.mean_negative_similarity}%</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3">
              <span className="text-slate-400">Separation Gap / Precision@1</span>
              <p className="mt-1 font-mono text-base font-bold text-sky-400">
                +{sem.similarity_separation_gap}% {sem.precision_at_1 != null ? `• P@1: ${(sem.precision_at_1 * 100).toFixed(1)}%` : ''}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ModelDashboardPage() {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState('real_world');

  useEffect(() => {
    api
      .getModelMetrics()
      .then((res) => {
        setMetrics(res);
        if (!res.real_world_evaluation) setActiveTab('synthetic');
      })
      .catch((err) => setError(err.message || 'Failed to load model metrics.'))
      .finally(() => setLoading(false));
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
      <div className="glass-card rounded-2xl p-6 text-center text-sm text-rose-300">
        {error}
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-10">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-white">ML Model Comparison &amp; Evaluation</h1>
          <p className="mt-1 text-sm text-slate-400">
            Leakage-free validation comparing Logistic Regression, Linear SVM, and Random Forest. Real-world and synthetic results are separated.
          </p>
        </div>

        <div className="flex rounded-xl border border-slate-800 bg-slate-900/70 p-1">
          <button
            onClick={() => setActiveTab('real_world')}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === 'real_world' ? 'bg-indigo-500 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            Real-World (Apache-2.0)
          </button>
          <button
            onClick={() => setActiveTab('synthetic')}
            className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              activeTab === 'synthetic' ? 'bg-indigo-500 text-white' : 'text-slate-400 hover:text-white'
            }`}
          >
            Synthetic 10-Class CSE Demo
          </button>
        </div>
      </div>

      {activeTab === 'real_world' ? (
        <EvaluationSection
          title="Real-World Public Dataset Benchmark (0xnbk/resume-domain-classifier-v1-en)"
          badge="Real-World Data (Apache-2.0)"
          badgeColor="border-emerald-500/35 bg-emerald-500/15 text-emerald-300"
          report={metrics?.real_world_evaluation}
        />
      ) : (
        <EvaluationSection
          title="10-Class CSE Technical Role Classifier (Active Inference Model)"
          badge="Synthetic Demonstration Data"
          badgeColor="border-amber-500/35 bg-amber-500/15 text-amber-300"
          report={metrics?.synthetic_evaluation || metrics}
        />
      )}
    </div>
  );
}
