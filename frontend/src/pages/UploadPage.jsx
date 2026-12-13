import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Briefcase,
  CheckCircle2,
  FileText,
  Loader2,
  Play,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { api } from '../api/client';
import AgentActivityPanel from '../components/AgentActivityPanel';

const TARGET_ROLES = [
  'Software Engineer',
  'Python Developer',
  'Java Developer',
  'Web Developer',
  'Data Analyst',
];

export default function UploadPage({ onAnalysisComplete }) {
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [uploadedResume, setUploadedResume] = useState(null);

  const [targetRole, setTargetRole] = useState('Software Engineer');
  const [jobDescription, setJobDescription] = useState('');
  const [useLlm, setUseLlm] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState('');

  const [analysisId, setAnalysisId] = useState(null);
  const [analysisState, setAnalysisState] = useState(null);

  const handleFileSelect = async (file) => {
    setError('');
    if (!file) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Invalid file format. Please upload a PDF (.pdf) file.');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError('File size exceeds the 10 MB limit.');
      return;
    }

    setSelectedFile(file);
    setUploading(true);
    setUploadProgress(0);
    setUploadedResume(null);
    setAnalysisId(null);
    setAnalysisState(null);

    try {
      const result = await api.uploadResumeWithProgress(file, setUploadProgress);
      setUploadedResume(result);
    } catch (err) {
      setError(err.message || 'Failed to upload and extract PDF.');
      setSelectedFile(null);
    } finally {
      setUploading(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleStartAnalysis = async () => {
    if (!uploadedResume || starting || analysisId) return;
    setError('');
    setStarting(true);
    try {
      const res = await api.startAnalysis({
        resume_id: uploadedResume.resume_id,
        target_role: targetRole,
        job_description: jobDescription.trim() || null,
        use_llm: useLlm,
      });
      setAnalysisId(res.analysis_id);
      setAnalysisState({
        analysis_status: res.status,
        current_stage: res.current_stage,
        stage_message: res.message,
      });
    } catch (err) {
      setError(err.message || 'Could not start AI analysis.');
    } finally {
      setStarting(false);
    }
  };

  // Poll real backend processing stages (350ms for fast local ML)
  useEffect(() => {
    if (!analysisId) return;
    let cancelled = false;
    const interval = setInterval(async () => {
      try {
        const data = await api.getAnalysis(analysisId);
        if (cancelled) return;
        setAnalysisState(data);
        if (data.analysis_status === 'completed') {
          clearInterval(interval);
          onAnalysisComplete(data.id);
        } else if (data.analysis_status === 'failed') {
          clearInterval(interval);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Lost connection while polling agent status.');
          clearInterval(interval);
        }
      }
    }, 350);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [analysisId, onAnalysisComplete]);

  const handleReset = async () => {
    if (uploadedResume && !analysisId) {
      try {
        await api.deleteResume(uploadedResume.resume_id);
      } catch {
        // ignore cleanup error
      }
    }
    setSelectedFile(null);
    setUploadedResume(null);
    setUploadProgress(0);
    setAnalysisId(null);
    setAnalysisState(null);
    setError('');
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Analyze Resume</h1>
        <p className="mt-1 text-sm text-slate-400">
          Upload a PDF resume and select a target role. No prompting needed—the agent runs all 8 stages automatically.
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-3 rounded-2xl border border-rose-500/35 bg-rose-500/10 p-4 text-sm text-rose-200">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
          <div>
            <p className="font-semibold">Validation / Processing Error</p>
            <p className="mt-0.5 text-xs text-rose-200/90">{error}</p>
          </div>
        </div>
      )}

      {/* Drag & Drop Upload Card */}
      <div className="glass-card rounded-2xl p-6">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          onClick={() => !uploading && !analysisId && fileInputRef.current?.click()}
          className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 text-center transition ${
            dragActive
              ? 'border-sky-400 bg-sky-500/10'
              : 'border-slate-700/80 bg-slate-900/40 hover:border-indigo-500/50 hover:bg-slate-900/70'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={(e) => handleFileSelect(e.target.files?.[0])}
          />
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/30">
            {uploading ? <Loader2 className="h-7 w-7 animate-spin" /> : <UploadCloud className="h-7 w-7" />}
          </div>
          <p className="mt-4 text-base font-semibold text-white">
            {uploading ? 'Extracting PDF Text...' : 'Drag & drop your PDF resume here'}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Supports selectable &amp; scanned PDFs (OCR enabled) • Max 10 MB
          </p>
        </div>

        {/* Upload Progress */}
        {uploading && (
          <div className="mt-4">
            <div className="mb-1 flex justify-between text-xs text-slate-400">
              <span>Uploading {selectedFile?.name}</span>
              <span>{uploadProgress}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full bg-gradient-to-r from-indigo-500 to-sky-400 transition-all"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}

        {/* Uploaded File Summary */}
        {uploadedResume && (
          <div className="mt-5 rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400">
                  <FileText className="h-5 w-5" />
                </div>
                <div>
                  <p className="flex items-center gap-2 text-sm font-semibold text-white">
                    {uploadedResume.original_filename}
                    <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                  </p>
                  <p className="text-xs text-slate-400">
                    {(uploadedResume.file_size_bytes / 1024).toFixed(1)} KB • {uploadedResume.page_count} page(s) •{' '}
                    {uploadedResume.character_count} chars via{' '}
                    <span className="font-mono text-sky-300">{uploadedResume.extraction_method}</span>
                  </p>
                </div>
              </div>
              {!analysisId && (
                <button
                  onClick={handleReset}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-800 hover:text-rose-300"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Remove
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Role & Optional Job Description */}
      <div className="glass-card rounded-2xl p-6 space-y-5">
        <div>
          <label className="mb-2 flex items-center gap-2 text-sm font-semibold text-white">
            <Briefcase className="h-4 w-4 text-sky-400" />
            Target Job Role
          </label>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
            {TARGET_ROLES.map((role) => (
              <button
                key={role}
                type="button"
                disabled={Boolean(analysisId)}
                onClick={() => setTargetRole(role)}
                className={`rounded-xl border px-3 py-2.5 text-xs font-semibold transition ${
                  targetRole === role
                    ? 'border-indigo-500 bg-indigo-500/20 text-white shadow-glow'
                    : 'border-slate-800 bg-slate-900/50 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                }`}
              >
                {role}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="mb-2 block text-sm font-semibold text-white">
            Optional Job Description
          </label>
          <textarea
            rows={5}
            disabled={Boolean(analysisId)}
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            placeholder="Paste the job description here for tailored skill-gap and keyword matching (leave blank for general fresher assessment)..."
            className="w-full rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-sm text-slate-200 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              disabled={Boolean(analysisId) || starting}
              checked={useLlm}
              onChange={(e) => setUseLlm(e.target.checked)}
              className="h-4 w-4 rounded border-slate-700 bg-slate-900 text-indigo-500 focus:ring-indigo-500"
            />
            <span>
              Enable Optional LLM Enhancement (Ollama/Gemini — slower; leave unchecked for 1–3s Local ML)
            </span>
          </label>
          <button
            type="button"
            disabled={!uploadedResume || Boolean(analysisId) || starting}
            onClick={handleStartAnalysis}
            className="gradient-border-btn inline-flex items-center gap-2.5 rounded-xl px-6 py-3 text-sm font-semibold text-white shadow-glow transition hover:opacity-95 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Play className="h-4 w-4" />
            {starting ? 'Starting...' : 'Analyse Resume'}
          </button>
        </div>
      </div>

      {/* Live Agent Activity Panel */}
      {analysisState && (
        <AgentActivityPanel
          currentStage={analysisState.current_stage}
          status={analysisState.analysis_status}
          stageMessage={analysisState.stage_message}
          errorMessage={analysisState.error_message}
        />
      )}
    </div>
  );
}
