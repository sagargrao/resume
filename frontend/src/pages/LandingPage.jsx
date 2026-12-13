import React from 'react';
import {
  ArrowRight,
  BarChart3,
  Bot,
  CheckCircle2,
  FileSearch,
  FileText,
  Layers,
  ShieldCheck,
  Sparkles,
  Target,
} from 'lucide-react';

const FEATURES = [
  {
    icon: FileSearch,
    title: 'PyMuPDF + OCR Extraction',
    desc: 'Extracts multi-page text accurately and automatically falls back to OCR for scanned PDFs.',
  },
  {
    icon: Bot,
    title: '8-Stage Autonomous Agent',
    desc: 'Executes extraction, skill taxonomy, quality audit, JD matching, scoring, and recommendations without prompts.',
  },
  {
    icon: Target,
    title: 'Job Description Matching',
    desc: 'Compares your skills and projects against target roles or pasted job descriptions to uncover exact gaps.',
  },
  {
    icon: BarChart3,
    title: 'Transparent 100-Point Rubric',
    desc: 'Every section score is mathematically explained across Skills, Projects, Education, ATS Structure, and Achievements.',
  },
  {
    icon: ShieldCheck,
    title: 'Prompt-Injection Defense',
    desc: 'Treats uploaded resumes as untrusted data with delimiter isolation, sanitization, and zero fabricated claims.',
  },
  {
    icon: FileText,
    title: 'Downloadable PDF Reports',
    desc: 'Export polished career analysis reports with skill gaps, recommendations, and a learning roadmap.',
  },
];

const WORKFLOW_STEPS = [
  { step: '01', title: 'Upload PDF Resume', desc: 'Drag and drop your resume PDF. Validated, sanitized, and parsed automatically.' },
  { step: '02', title: 'Select Role or Paste JD', desc: 'Choose a target role like Python Developer or paste any custom job description.' },
  { step: '03', title: 'Autonomous Agent Runs', desc: 'Watch real-time backend stages execute information extraction, skill mapping, and scoring.' },
  { step: '04', title: 'Review & Export Report', desc: 'Explore interactive charts, fix weak sections, and download your structured PDF report.' },
];

export default function LandingPage({ onNavigate }) {
  return (
    <div className="min-h-screen bg-[#080D18] text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-slate-800/70 bg-[#080D18]/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-sky-400 shadow-glow">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <span className="text-lg font-bold tracking-tight text-white">
              Resume<span className="text-sky-400">AI</span>
            </span>
          </div>

          <nav className="hidden items-center gap-8 text-sm font-medium text-slate-300 md:flex">
            <a href="#features" className="transition hover:text-white">Features</a>
            <a href="#how-it-works" className="transition hover:text-white">How It Works</a>
            <button onClick={() => onNavigate('dashboard')} className="transition hover:text-white">
              Dashboard
            </button>
          </nav>

          <div className="flex items-center gap-3">
            <button
              onClick={() => onNavigate('dashboard')}
              className="rounded-xl border border-slate-700/80 bg-slate-900/70 px-4 py-2 text-sm font-medium text-slate-200 transition hover:border-slate-600 hover:bg-slate-800"
            >
              Open Dashboard
            </button>
            <button
              onClick={() => onNavigate('upload')}
              className="gradient-border-btn flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white shadow-glow transition hover:opacity-95"
            >
              Upload Resume
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-20 pb-24">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.18),transparent_60%)]" />
        <div className="relative mx-auto max-w-5xl px-4 text-center sm:px-6 lg:px-8">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 text-xs font-semibold text-indigo-300">
            <Layers className="h-3.5 w-3.5 text-sky-400" />
            Task-Specific Autonomous AI Agent • Zero Prompting Required
          </div>
          <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-6xl">
            Analyze Your Resume with{' '}
            <span className="bg-gradient-to-r from-indigo-400 via-sky-400 to-indigo-300 bg-clip-text text-transparent">
              Precision &amp; Transparency
            </span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-slate-400 sm:text-lg">
            ResumeAI is an autonomous career-intelligence agent. Upload your PDF resume and optional job description—our
            8-stage pipeline extracts structured credentials, audits ATS readiness, detects skill gaps, and computes a
            transparent 100-point score.
          </p>

          <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
            <button
              onClick={() => onNavigate('upload')}
              className="gradient-border-btn flex w-full items-center justify-center gap-2.5 rounded-xl px-7 py-3.5 text-base font-semibold text-white shadow-glow transition hover:scale-[1.01] sm:w-auto"
            >
              Upload Resume for Analysis
              <ArrowRight className="h-5 w-5" />
            </button>
            <button
              onClick={() => onNavigate('dashboard')}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700/80 bg-[#111827] px-7 py-3.5 text-base font-semibold text-slate-200 transition hover:border-slate-600 hover:bg-slate-800 sm:w-auto"
            >
              View Analytics Dashboard
            </button>
          </div>

          <div className="mt-10 flex flex-wrap items-center justify-center gap-6 text-xs font-medium text-slate-400">
            <span className="flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-400" /> Configurable Local Ollama or Cloud LLM</span>
            <span className="flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-400" /> MySQL Persistence &amp; History</span>
            <span className="flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-400" /> Exportable PDF Reports</span>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-slate-800/70 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-12 text-center">
            <h2 className="text-3xl font-bold text-white">Engineered for Real Career Evaluation</h2>
            <p className="mt-3 text-sm text-slate-400">
              Built with FastAPI, PyMuPDF, RapidOCR, MySQL, and Pydantic-validated AI pipelines.
            </p>
          </div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((feat) => {
              const Icon = feat.icon;
              return (
                <div
                  key={feat.title}
                  className="glass-card rounded-2xl p-6 transition hover:-translate-y-0.5 hover:border-indigo-500/35"
                >
                  <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/25">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-base font-semibold text-white">{feat.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-slate-400">{feat.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="border-t border-slate-800/70 bg-[#0B1120]/50 py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="mb-12 text-center">
            <h2 className="text-3xl font-bold text-white">How the Autonomous Agent Works</h2>
            <p className="mt-3 text-sm text-slate-400">Four effortless user steps powering eight backend analysis stages.</p>
          </div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {WORKFLOW_STEPS.map((item) => (
              <div key={item.step} className="glass-card rounded-2xl p-6">
                <span className="font-mono text-xs font-bold tracking-widest text-sky-400">STEP {item.step}</span>
                <h3 className="mt-3 text-base font-semibold text-white">{item.title}</h3>
                <p className="mt-2 text-sm text-slate-400">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-800/80 py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
          <p>ResumeAI — CSE Mini Project • Autonomous AI Resume Analyzer Agent</p>
          <p>FastAPI • React • Tailwind CSS • MySQL • PyMuPDF • Configurable LLM</p>
        </div>
      </footer>
    </div>
  );
}
