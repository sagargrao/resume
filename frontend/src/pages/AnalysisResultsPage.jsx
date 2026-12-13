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
import {
  AlertTriangle,
  Award,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  CheckCircle2,
  Download,
  GraduationCap,
  Info,
  Lightbulb,
  Loader2,
  Mail,
  MapPin,
  Phone,
  ShieldAlert,
  Sparkles,
  User,
  Wrench,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import ScoreRing from '../components/ScoreRing';
import AgentActivityPanel from '../components/AgentActivityPanel';

export default function AnalysisResultsPage({ analysisId }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showComparison, setShowComparison] = useState(false);

  useEffect(() => {
    if (!analysisId) return;
    let active = true;
    setLoading(true);
    api
      .getAnalysis(analysisId)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err.message || 'Failed to load analysis report.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [analysisId]);

  const handleToggleSave = async () => {
    try {
      const res = await api.toggleSaveAnalysis(analysisId);
      setData((prev) => ({ ...prev, is_saved: res.is_saved }));
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading) {
    return (
      <div className="flex h-72 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-400" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="glass-card rounded-2xl p-6 text-center text-sm text-rose-300">
        {error || 'No analysis selected.'}
      </div>
    );
  }

  if (data.analysis_status !== 'completed' || !data.report) {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold text-white">Analysis #{data.id}</h1>
        <AgentActivityPanel
          currentStage={data.current_stage}
          status={data.analysis_status}
          stageMessage={data.stage_message}
          errorMessage={data.error_message}
        />
      </div>
    );
  }

  const report = data.report;
  const overview = report.candidate_overview || {};
  const skillsData = report.skill_analysis?.skills || [];
  const quality = report.quality_analysis || {};
  const jobMatch = report.job_match || {};
  const scoring = report.scoring || {};
  const recs = report.recommendations || {};
  const mlInsights = report.ml_insights || null;
  const improvement = report.resume_improvement || null;
  const perf = report.performance || null;
  const secNotes = report.security_notes || {};

  const technicalSkills = skillsData.filter((s) => s.category !== 'Soft Skills');
  const softSkills = skillsData.filter((s) => s.category === 'Soft Skills');

  const sectionChartData = (scoring.section_scores || []).map((s) => ({
    name: s.section.replace(' & ', '\n& '),
    pct: s.max_score ? Math.round((s.score / s.max_score) * 100) : 0,
    score: s.score,
    max: s.max_score,
  }));

  return (
    <div className="space-y-6 pb-12">
      {/* Top Action Bar */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <span className="font-mono text-xs uppercase tracking-wider text-sky-400">
            Report #{data.id} • {data.target_role}
            {perf?.total_analysis_ms != null && (
              <span className="ml-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300">
                Processed in {(perf.total_analysis_ms / 1000).toFixed(2)}s
              </span>
            )}
          </span>
          <h1 className="mt-1 text-2xl font-bold text-white">
            {overview.full_name || data.original_filename}
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={handleToggleSave}
            className={`inline-flex items-center gap-2 rounded-xl border px-4 py-2 text-sm font-medium transition ${
              data.is_saved
                ? 'border-amber-500/40 bg-amber-500/15 text-amber-300'
                : 'border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800'
            }`}
          >
            {data.is_saved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
            {data.is_saved ? 'Saved' : 'Save Report'}
          </button>
          <a
            href={api.getReportDownloadUrl(data.id)}
            target="_blank"
            rel="noreferrer"
            className="gradient-border-btn inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold text-white shadow-glow transition hover:opacity-95"
          >
            <Download className="h-4 w-4" />
            Download PDF Report
          </a>
        </div>
      </div>

      {secNotes.prompt_injection_detected && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 text-xs text-amber-200">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
          <div>
            <p className="font-semibold">Prompt-Injection Attempt Neutralized</p>
            <p className="mt-0.5 text-amber-200/80">
              Instruction-like text was detected inside the uploaded PDF and safely isolated so it could not influence scoring.
            </p>
          </div>
        </div>
      )}

      {/* 1, 2, 13: Score Rings & ATS Assessment */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="glass-card flex items-center justify-around rounded-2xl p-6 lg:col-span-2">
          <ScoreRing score={data.overall_score} label="Overall Score" color="#6366F1" />
          <ScoreRing score={data.job_match_score} label="Job Match %" color="#38BDF8" />
          <ScoreRing score={quality.ats_compatibility_score} label="ATS Readiness" color="#10B981" />
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h2 className="flex items-center gap-2 text-base font-semibold text-white">
            <Sparkles className="h-4 w-4 text-emerald-400" />
            ATS Compatibility Assessment
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-300">{quality.ats_assessment}</p>
          <p className="mt-3 flex items-start gap-1.5 text-[11px] text-slate-500">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            {scoring.disclaimer}
          </p>
        </div>
      </div>

      {/* Custom ML Classifier & Pretrained Semantic Matcher Insights */}
      {mlInsights && (
        <div className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-base font-semibold text-white">
              <Sparkles className="h-4 w-4 text-indigo-400" />
              ML Model Classification &amp; Semantic Matching
            </h2>
            <span className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 font-mono text-[11px] text-indigo-300">
              Engine: {mlInsights.analysis_engine} • Classifier {mlInsights.classifier_model_version}
            </span>
          </div>

          {mlInsights.fallback_reason && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
              <strong>Graceful Fallback Active:</strong> External LLM was unavailable ({mlInsights.fallback_reason}).
              Analysis completed using our trained ML classifier, pretrained SentenceTransformer embeddings, and deterministic rubric.
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <span className="text-xs uppercase tracking-wider text-slate-400">Predicted Job Category</span>
              <p className="mt-1 text-lg font-bold text-white">{mlInsights.predicted_category}</p>
              <p className="mt-1 text-[11px] text-slate-500">
                Custom-trained TF-IDF + {mlInsights.classifier_model_type}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <span className="text-xs uppercase tracking-wider text-slate-400">Semantic Similarity</span>
              <p className="mt-1 text-lg font-bold text-sky-400">{mlInsights.semantic_similarity_score}%</p>
              <p className="mt-1 text-[11px] text-slate-500">
                Pretrained embeddings ({mlInsights.embedding_model})
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
              <span className="text-xs uppercase tracking-wider text-slate-400">Skill Coverage</span>
              <p className="mt-1 text-lg font-bold text-emerald-400">{mlInsights.skill_coverage_percentage}%</p>
              <p className="mt-1 text-[11px] text-slate-500">
                Related skills: {mlInsights.related_skills?.length || 0}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* AI Resume Improvement & Layout-Preserving PDF Generator */}
      {improvement && (
        <div className="glass-card rounded-2xl p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                <Sparkles className="h-4 w-4 text-sky-400" />
                AI Resume Improvement &amp; PDF Generator
              </h2>
              <p className="mt-0.5 text-xs text-slate-400">
                {improvement.preservation_note || 'Preserves original formatting while strengthening wording and verified keywords.'}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => setShowComparison((v) => !v)}
                className="rounded-xl border border-slate-700 bg-slate-900 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800"
              >
                {showComparison ? 'Hide Resume Comparison' : 'View Resume Comparison'}
              </button>
              <a
                href={api.getImprovedResumeDownloadUrl(data.id)}
                target="_blank"
                rel="noreferrer"
                className="gradient-border-btn inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold text-white shadow-glow transition hover:opacity-95"
              >
                <Download className="h-4 w-4" />
                Download Improved Resume PDF
              </a>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
              <span className="text-[11px] uppercase tracking-wider text-slate-400">Original Resume Score</span>
              <p className="mt-1 font-mono text-xl font-bold text-slate-200">{improvement.original_resume_score} / 100</p>
            </div>
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-3.5">
              <span className="text-[11px] uppercase tracking-wider text-emerald-300">Improved Resume Score</span>
              <p className="mt-1 font-mono text-xl font-bold text-emerald-400">{improvement.improved_resume_score} / 100</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
              <span className="text-[11px] uppercase tracking-wider text-slate-400">Job Description Match</span>
              <p className="mt-1 font-mono text-xl font-bold text-sky-400">{improvement.job_description_match}%</p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-3 text-xs">
            <div className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3.5">
              <p className="font-semibold text-emerald-300 mb-2">Added Relevant Keywords ({improvement.added_relevant_keywords?.length || 0})</p>
              <div className="flex flex-wrap gap-1.5">
                {(improvement.added_relevant_keywords || []).map((kw, i) => (
                  <span key={i} className="rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-200">{kw}</span>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3.5">
              <p className="font-semibold text-rose-300 mb-2">Missing Keywords ({improvement.missing_keywords?.length || 0})</p>
              <div className="flex flex-wrap gap-1.5">
                {(improvement.missing_keywords || []).map((kw, i) => (
                  <span key={i} className="rounded bg-rose-500/15 px-2 py-0.5 text-rose-200">{kw}</span>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3.5">
              <p className="font-semibold text-amber-300 mb-2">Skills to Develop ({improvement.skills_to_develop?.length || 0})</p>
              <div className="flex flex-wrap gap-1.5">
                {(improvement.skills_to_develop || []).map((sk, i) => (
                  <span key={i} className="rounded bg-amber-500/15 px-2 py-0.5 text-amber-200">{sk}</span>
                ))}
              </div>
            </div>
          </div>

          {improvement.ats_recommendations?.length > 0 && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/40 p-3.5 text-xs text-slate-300">
              <p className="font-semibold text-white mb-1.5">ATS Recommendations</p>
              <ul className="space-y-1">
                {improvement.ats_recommendations.map((r, i) => (
                  <li key={i}>• {r}</li>
                ))}
              </ul>
            </div>
          )}

          {showComparison && (
            <div className="space-y-3 border-t border-slate-800 pt-4">
              <h3 className="text-sm font-semibold text-white">Side-by-Side Resume Comparison</h3>
              {improvement.rewrites?.length > 0 && (
                <div className="space-y-2">
                  {improvement.rewrites.map((rw, idx) => (
                    <div key={idx} className="grid gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs md:grid-cols-2">
                      <div>
                        <span className="font-semibold text-rose-300">Original</span>
                        <p className="mt-1 text-slate-400">{rw.original_text}</p>
                      </div>
                      <div>
                        <span className="font-semibold text-emerald-300">Improved</span>
                        <p className="mt-1 text-slate-200">{rw.improved_text}</p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5">
                  <p className="mb-2 text-xs font-semibold text-slate-400">Full Original Text</p>
                  <pre className="max-h-64 overflow-y-auto whitespace-pre-wrap font-mono text-[11px] text-slate-400">
                    {improvement.original_text}
                  </pre>
                </div>
                <div className="rounded-xl border border-emerald-500/25 bg-slate-950/70 p-3.5">
                  <p className="mb-2 text-xs font-semibold text-emerald-300">Full Improved Text</p>
                  <pre className="max-h-64 overflow-y-auto whitespace-pre-wrap font-mono text-[11px] text-slate-200">
                    {improvement.improved_text}
                  </pre>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 14: Section-wise Scoring Chart + Explanations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 text-base font-semibold text-white">Section-Wise Score Breakdown</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sectionChartData} layout="vertical" margin={{ left: 20, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.1)" />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94A3B8', fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={140} tick={{ fill: '#CBD5E1', fontSize: 11 }} />
                <Tooltip
                  formatter={(val, _name, props) => [`${props.payload.score} / ${props.payload.max} (${val}%)`, 'Score']}
                  contentStyle={{ backgroundColor: '#111827', borderColor: '#334155', borderRadius: '0.75rem' }}
                />
                <Bar dataKey="pct" fill="#6366F1" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-6 space-y-3">
          <h2 className="text-base font-semibold text-white">Transparent Scoring Rubric</h2>
          {(scoring.section_scores || []).map((sec) => {
            const pct = sec.max_score ? Math.round((sec.score / sec.max_score) * 100) : 0;
            return (
              <div key={sec.section} className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3">
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span className="text-slate-200">{sec.section}</span>
                  <span className="font-mono text-sky-400">
                    {sec.score} / {sec.max_score}
                  </span>
                </div>
                <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-800">
                  <div className="h-full bg-gradient-to-r from-indigo-500 to-sky-400" style={{ width: `${pct}%` }} />
                </div>
                <p className="mt-1.5 text-xs text-slate-400">{sec.explanation}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* 3 & 4: Personal Info & Education */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <User className="h-4 w-4 text-indigo-400" />
            Personal Information
          </h2>
          <div className="space-y-2.5 text-sm">
            <div className="flex items-center gap-2 text-slate-300">
              <User className="h-4 w-4 text-slate-500" />
              <span>{overview.full_name || 'Not provided'}</span>
            </div>
            <div className="flex items-center gap-2 text-slate-300">
              <Mail className="h-4 w-4 text-slate-500" />
              <span>{overview.email || 'Not provided'}</span>
            </div>
            <div className="flex items-center gap-2 text-slate-300">
              <Phone className="h-4 w-4 text-slate-500" />
              <span>{overview.phone || 'Not provided'}</span>
            </div>
            <div className="flex items-center gap-2 text-slate-300">
              <MapPin className="h-4 w-4 text-slate-500" />
              <span>{overview.location || 'Not provided'}</span>
            </div>
          </div>
          {overview.career_objective_or_summary && (
            <div className="mt-4 rounded-xl border border-slate-800 bg-slate-900/50 p-3 text-xs leading-relaxed text-slate-300">
              <span className="font-semibold text-slate-200">Summary: </span>
              {overview.career_objective_or_summary}
            </div>
          )}
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <GraduationCap className="h-4 w-4 text-sky-400" />
            Education Details
          </h2>
          {overview.education?.length > 0 ? (
            <div className="space-y-3">
              {overview.education.map((edu, idx) => (
                <div key={idx} className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3.5 text-sm">
                  <p className="font-semibold text-white">
                    {edu.degree || 'Degree'} {edu.field_of_study ? `in ${edu.field_of_study}` : ''}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-400">{edu.institution || 'Institution not specified'}</p>
                  <div className="mt-1.5 flex flex-wrap gap-3 text-xs text-sky-300">
                    {edu.year_or_duration && <span>{edu.year_or_duration}</span>}
                    {edu.grade_or_cgpa && <span>Grade: {edu.grade_or_cgpa}</span>}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-500">No education entries detected in this resume.</p>
          )}
        </div>
      </div>

      {/* 5, 6, 11: Technical Skills, Soft Skills & Missing Skills */}
      <div className="glass-card rounded-2xl p-6 space-y-5">
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <Wrench className="h-4 w-4 text-indigo-400" />
          Skill Taxonomy &amp; Gap Analysis
        </h2>

        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Technical Skills ({technicalSkills.length})
          </h3>
          {technicalSkills.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {technicalSkills.map((s, idx) => (
                <span
                  key={idx}
                  title={`${s.category} (${s.source_type})`}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium ${
                    s.source_type === 'explicit'
                      ? 'border-indigo-500/30 bg-indigo-500/15 text-indigo-200'
                      : 'border-sky-500/30 bg-sky-500/10 text-sky-200'
                  }`}
                >
                  {s.skill_name}
                  <span className="text-[10px] opacity-65">• {s.source_type}</span>
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No technical skills detected.</p>
          )}
        </div>

        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Soft Skills ({softSkills.length})
          </h3>
          {softSkills.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {softSkills.map((s, idx) => (
                <span
                  key={idx}
                  className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-200"
                >
                  {s.skill_name}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No soft skills explicitly detected.</p>
          )}
        </div>

        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-rose-400">
            Missing Required Skills for {data.target_role} ({jobMatch.missing_required_skills?.length || 0})
          </h3>
          {jobMatch.missing_required_skills?.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {jobMatch.missing_required_skills.map((skill, idx) => (
                <span
                  key={idx}
                  className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-xs font-medium text-rose-300"
                >
                  + {skill}
                </span>
              ))}
            </div>
          ) : (
            <p className="text-xs text-emerald-400">No critical missing skills identified for this role.</p>
          )}
        </div>
      </div>

      {/* 7 & 8: Projects & Experience */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <Award className="h-4 w-4 text-sky-400" />
            Project Experience ({overview.projects?.length || 0})
          </h2>
          {overview.projects?.length > 0 ? (
            <div className="space-y-3">
              {overview.projects.map((p, idx) => (
                <div key={idx} className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3.5">
                  <p className="text-sm font-semibold text-white">{p.title}</p>
                  {p.description && <p className="mt-1 text-xs text-slate-400">{p.description}</p>}
                  {p.technologies?.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {p.technologies.map((t, i) => (
                        <span key={i} className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-300">
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-500">No projects extracted.</p>
          )}
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-white">
            <Briefcase className="h-4 w-4 text-indigo-400" />
            Internship &amp; Work Experience
          </h2>
          {[...(overview.internships || []), ...(overview.work_experience || [])].length > 0 ? (
            <div className="space-y-3">
              {[...(overview.internships || []), ...(overview.work_experience || [])].map((exp, idx) => (
                <div key={idx} className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-3.5">
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-semibold text-white">{exp.role || 'Role'}</p>
                    <span className="rounded-full bg-indigo-500/15 px-2 py-0.5 text-[10px] uppercase text-indigo-300">
                      {exp.experience_type}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400">
                    {exp.organization || 'Organization'} {exp.duration ? `• ${exp.duration}` : ''}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-500">No internship or work experience entries detected.</p>
          )}
        </div>
      </div>

      {/* 9 & 10: Strengths & Weaknesses */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-emerald-300">
            <CheckCircle2 className="h-4 w-4" />
            Key Strengths
          </h2>
          <ul className="space-y-2 text-sm text-slate-300">
            {(quality.strengths || []).map((st, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                <span>{st}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="glass-card rounded-2xl p-6">
          <h2 className="mb-3 flex items-center gap-2 text-base font-semibold text-amber-300">
            <AlertTriangle className="h-4 w-4" />
            Areas for Improvement
          </h2>
          <ul className="space-y-2 text-sm text-slate-300">
            {(quality.weaknesses || []).map((wk, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                <span>{wk}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* 12: Improvement Recommendations & Learning Roadmap */}
      <div className="glass-card rounded-2xl p-6 space-y-5">
        <h2 className="flex items-center gap-2 text-base font-semibold text-white">
          <Lightbulb className="h-4 w-4 text-amber-400" />
          Tailored Recommendations &amp; Learning Roadmap
        </h2>
        <div className="grid gap-3 md:grid-cols-2">
          {(recs.recommendations || []).map((rec, idx) => (
            <div key={idx} className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-4">
              <div className="mb-1.5 flex items-center justify-between">
                <span className="text-xs font-semibold text-sky-400">{rec.category}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                    rec.priority === 'high'
                      ? 'bg-rose-500/15 text-rose-300'
                      : rec.priority === 'medium'
                      ? 'bg-amber-500/15 text-amber-300'
                      : 'bg-slate-700 text-slate-300'
                  }`}
                >
                  {rec.priority}
                </span>
              </div>
              <p className="text-sm text-slate-200">{rec.recommendation}</p>
              {rec.rationale && <p className="mt-1 text-xs text-slate-400">{rec.rationale}</p>}
            </div>
          ))}
        </div>

        {recs.learning_roadmap?.length > 0 && (
          <div className="rounded-xl border border-indigo-500/25 bg-indigo-500/5 p-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-indigo-300">
              Suggested Learning Roadmap
            </h3>
            <ol className="space-y-1.5 text-sm text-slate-300">
              {recs.learning_roadmap.map((step, i) => (
                <li key={i}>
                  <span className="font-mono font-bold text-sky-400">{i + 1}. </span>
                  {step}
                </li>
              ))}
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}
