import React from 'react';
import { CheckCircle2, CircleDashed, Loader2, XCircle, Bot } from 'lucide-react';

export const AGENT_STAGES = [
  { key: 'reading_resume', label: 'Reading Resume & Security Check' },
  { key: 'extracting_info', label: 'Extracting Structured Information' },
  { key: 'identifying_skills', label: 'Identifying & Categorizing Skills' },
  { key: 'evaluating_quality', label: 'Evaluating Resume Quality & ATS' },
  { key: 'matching_job', label: 'Matching Job Requirements' },
  { key: 'calculating_scores', label: 'Calculating Transparent Scores' },
  { key: 'generating_recommendations', label: 'Generating Career Recommendations' },
  { key: 'preparing_report', label: 'Preparing Final Report' },
];

export default function AgentActivityPanel({ currentStage, status, stageMessage, errorMessage }) {
  const currentIdx = AGENT_STAGES.findIndex((s) => s.key === currentStage);
  const isCompleted = status === 'completed';
  const isFailed = status === 'failed';

  return (
    <div className="glass-card rounded-2xl p-6">
      <div className="mb-5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/20 text-indigo-400 ring-1 ring-indigo-500/30">
            <Bot className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-white">Autonomous Agent Pipeline</h3>
            <p className="text-xs text-slate-400">
              {stageMessage || 'Executing task-specific resume analysis stages...'}
            </p>
          </div>
        </div>
        <span
          className={`rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-wider ${
            isCompleted
              ? 'bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/30'
              : isFailed
              ? 'bg-rose-500/15 text-rose-400 ring-1 ring-rose-500/30'
              : 'bg-sky-500/15 text-sky-400 ring-1 ring-sky-500/30'
          }`}
        >
          {status}
        </span>
      </div>

      {isFailed && errorMessage && (
        <div className="mb-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-sm text-rose-300">
          <div className="flex items-start gap-2.5">
            <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <div>
              <p className="font-semibold">Agent Execution Stopped</p>
              <p className="mt-1 text-xs text-rose-200/90">{errorMessage}</p>
            </div>
          </div>
        </div>
      )}

      <div className="grid gap-2.5 sm:grid-cols-2">
        {AGENT_STAGES.map((stage, idx) => {
          let state = 'pending';
          if (isCompleted) {
            state = 'done';
          } else if (isFailed) {
            state = idx < currentIdx ? 'done' : idx === currentIdx ? 'failed' : 'pending';
          } else if (idx < currentIdx) {
            state = 'done';
          } else if (idx === currentIdx) {
            state = 'active';
          }

          return (
            <div
              key={stage.key}
              className={`flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-sm transition-all ${
                state === 'done'
                  ? 'border-emerald-500/25 bg-emerald-500/5 text-emerald-200'
                  : state === 'active'
                  ? 'border-indigo-500/40 bg-indigo-500/10 text-white shadow-glow'
                  : state === 'failed'
                  ? 'border-rose-500/35 bg-rose-500/10 text-rose-200'
                  : 'border-slate-800/80 bg-slate-900/40 text-slate-500'
              }`}
            >
              {state === 'done' && <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />}
              {state === 'active' && <Loader2 className="h-4 w-4 shrink-0 animate-spin text-sky-400" />}
              {state === 'failed' && <XCircle className="h-4 w-4 shrink-0 text-rose-400" />}
              {state === 'pending' && <CircleDashed className="h-4 w-4 shrink-0 text-slate-600" />}
              <span className="truncate font-medium">{stage.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
