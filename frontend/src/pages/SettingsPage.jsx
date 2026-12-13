import React, { useEffect, useState } from 'react';
import { CheckCircle2, Cpu, Loader2, LogOut, Save, Shield, UserCheck, XCircle } from 'lucide-react';
import { api } from '../api/client';

export default function SettingsPage({ mode = 'ai-config', onHealthRefresh }) {
  // AI Config state
  const [aiCfg, setAiCfg] = useState({
    provider: 'ollama',
    model: 'llama3.2',
    ollama_base_url: 'http://localhost:11434',
    ai_base_url: '',
    api_key: '',
    has_api_key: false,
  });
  const [aiTestResult, setAiTestResult] = useState(null);
  const [savingAi, setSavingAi] = useState(false);
  const [testingAi, setTestingAi] = useState(false);
  const [mlStatus, setMlStatus] = useState(null);
  const [mlMetrics, setMlMetrics] = useState(null);

  // Profile / Auth state
  const [authMode, setAuthMode] = useState('login');
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '' });
  const [user, setUser] = useState(null);
  const [authMessage, setAuthMessage] = useState('');
  const [authError, setAuthError] = useState('');

  useEffect(() => {
    api.getAISettings().then((d) => setAiCfg((prev) => ({ ...prev, ...d }))).catch(() => {});
    api.getModelStatus().then(setMlStatus).catch(() => {});
    api.getModelMetrics().then(setMlMetrics).catch(() => {});
    if (localStorage.getItem('resumeai_token')) {
      api.getMe().then(setUser).catch(() => localStorage.removeItem('resumeai_token'));
    }
  }, []);

  const handleSaveAI = async (e) => {
    e.preventDefault();
    setSavingAi(true);
    setAiTestResult(null);
    try {
      const updated = await api.updateAISettings({
        provider: aiCfg.provider,
        model: aiCfg.model,
        ollama_base_url: aiCfg.ollama_base_url,
        ai_base_url: aiCfg.ai_base_url,
        api_key: aiCfg.api_key || undefined,
      });
      setAiCfg((prev) => ({ ...prev, ...updated, api_key: '' }));
      if (onHealthRefresh) onHealthRefresh();
    } catch (err) {
      setAiTestResult({ available: false, detail: err.message });
    } finally {
      setSavingAi(false);
    }
  };

  const handleTestAI = async () => {
    setTestingAi(true);
    try {
      const res = await api.testAISettings();
      setAiTestResult(res);
      if (onHealthRefresh) onHealthRefresh();
    } catch (err) {
      setAiTestResult({ available: false, detail: err.message });
    } finally {
      setTestingAi(false);
    }
  };

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError('');
    setAuthMessage('');
    try {
      const res =
        authMode === 'register'
          ? await api.register(authForm)
          : await api.login({ email: authForm.email, password: authForm.password });
      localStorage.setItem('resumeai_token', res.access_token);
      setUser(res.user);
      setAuthMessage(authMode === 'register' ? 'Account created & signed in.' : 'Signed in successfully.');
    } catch (err) {
      setAuthError(err.message);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('resumeai_token');
    setUser(null);
    setAuthMessage('Signed out.');
  };

  if (mode === 'ai-config') {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-white">AI Model Configuration</h1>
          <p className="mt-1 text-sm text-slate-400">
            Switch between local Ollama or cloud LLM APIs. API keys are never exposed in frontend code.
          </p>
        </div>

        <form onSubmit={handleSaveAI} className="glass-card rounded-2xl p-6 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                AI Provider
              </label>
              <select
                value={aiCfg.provider}
                onChange={(e) => setAiCfg({ ...aiCfg, provider: e.target.value })}
                className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              >
                <option value="ollama">Ollama (Local LLM)</option>
                <option value="openai">OpenAI</option>
                <option value="openai_compatible">OpenAI-Compatible (Groq / OpenRouter / vLLM)</option>
                <option value="gemini">Google Gemini API</option>
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                Model Name
              </label>
              <input
                type="text"
                value={aiCfg.model}
                onChange={(e) => setAiCfg({ ...aiCfg, model: e.target.value })}
                placeholder="e.g. llama3.2, gpt-4o-mini, gemini-2.0-flash"
                className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          {aiCfg.provider === 'ollama' ? (
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                Ollama Base URL
              </label>
              <input
                type="text"
                value={aiCfg.ollama_base_url}
                onChange={(e) => setAiCfg({ ...aiCfg, ollama_base_url: e.target.value })}
                className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                  API Key {aiCfg.has_api_key ? '(Configured)' : '(Not set)'}
                </label>
                <input
                  type="password"
                  value={aiCfg.api_key}
                  onChange={(e) => setAiCfg({ ...aiCfg, api_key: e.target.value })}
                  placeholder="Enter new key to update..."
                  className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>
              {aiCfg.provider === 'openai_compatible' && (
                <div>
                  <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Custom Base URL
                  </label>
                  <input
                    type="text"
                    value={aiCfg.ai_base_url}
                    onChange={(e) => setAiCfg({ ...aiCfg, ai_base_url: e.target.value })}
                    placeholder="https://api.groq.com/openai/v1"
                    className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
                  />
                </div>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="submit"
              disabled={savingAi}
              className="gradient-border-btn inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold text-white"
            >
              {savingAi ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Save Configuration
            </button>
            <button
              type="button"
              onClick={handleTestAI}
              disabled={testingAi}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
            >
              {testingAi ? <Loader2 className="h-4 w-4 animate-spin" /> : <Cpu className="h-4 w-4 text-sky-400" />}
              Test Connection
            </button>
          </div>

          {aiTestResult && (
            <div
              className={`mt-3 flex items-start gap-2.5 rounded-xl border p-3.5 text-sm ${
                aiTestResult.available
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-200'
              }`}
            >
              {aiTestResult.available ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              ) : (
                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
              )}
              <div>
                <p className="font-semibold">{aiTestResult.available ? 'AI Provider Ready' : 'AI Provider Unavailable'}</p>
                <p className="text-xs opacity-90">{aiTestResult.detail}</p>
              </div>
            </div>
          )}
        </form>

        {mlStatus && (
          <div className="glass-card rounded-2xl p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Custom ML Model &amp; Semantic Matcher Status</h2>
              <span
                className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  mlStatus.classifier_ready ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'
                }`}
              >
                {mlStatus.classifier_ready ? 'Model Loaded' : 'Not Trained'}
              </span>
            </div>
            <div className="grid gap-3 text-xs sm:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3">
                <p className="text-slate-400">Classifier</p>
                <p className="mt-1 font-semibold text-white">
                  {mlStatus.metadata?.model_name || 'Unavailable'} ({mlStatus.metadata?.model_version || '—'})
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3">
                <p className="text-slate-400">Semantic Matcher (Pretrained)</p>
                <p className="mt-1 font-semibold text-sky-300">
                  {mlStatus.semantic_matcher?.embedding_model || 'tfidf_cosine_fallback'}
                </p>
              </div>
            </div>
            {mlMetrics && (
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3 text-xs text-slate-300">
                Held-out Test Metrics ({mlMetrics.test_samples} samples, source: {mlMetrics.dataset_source}
                {mlMetrics.is_synthetic_demo ? ' — synthetic demo' : ''}):{' '}
                <span className="font-mono text-emerald-300">
                  Accuracy {(mlMetrics.accuracy * 100).toFixed(1)}% • F1-Macro {(mlMetrics.f1_macro * 100).toFixed(1)}%
                </span>
              </div>
            )}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Profile &amp; Security Settings</h1>
        <p className="mt-1 text-sm text-slate-400">
          Optional user account management backed by bcrypt password hashing and JWT authentication.
        </p>
      </div>

      {authMessage && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-300">
          {authMessage}
        </div>
      )}
      {authError && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-sm text-rose-300">
          {authError}
        </div>
      )}

      {user ? (
        <div className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-500/20 text-indigo-400">
                <UserCheck className="h-6 w-6" />
              </div>
              <div>
                <p className="text-lg font-bold text-white">{user.name}</p>
                <p className="text-sm text-slate-400">{user.email}</p>
              </div>
            </div>
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-300 hover:bg-slate-800"
            >
              <LogOut className="h-4 w-4" /> Sign Out
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={handleAuthSubmit} className="glass-card rounded-2xl p-6 space-y-4">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setAuthMode('login')}
              className={`rounded-xl px-4 py-2 text-xs font-semibold ${
                authMode === 'login' ? 'bg-indigo-500 text-white' : 'bg-slate-900 text-slate-400'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setAuthMode('register')}
              className={`rounded-xl px-4 py-2 text-xs font-semibold ${
                authMode === 'register' ? 'bg-indigo-500 text-white' : 'bg-slate-900 text-slate-400'
              }`}
            >
              Create Account
            </button>
          </div>

          {authMode === 'register' && (
            <div>
              <label className="mb-1 block text-xs text-slate-400">Full Name</label>
              <input
                type="text"
                required
                value={authForm.name}
                onChange={(e) => setAuthForm({ ...authForm, name: e.target.value })}
                className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
              />
            </div>
          )}
          <div>
            <label className="mb-1 block text-xs text-slate-400">Email</label>
            <input
              type="email"
              required
              value={authForm.email}
              onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
              className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={authForm.password}
              onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
              className="w-full rounded-xl border border-slate-800 bg-slate-950 px-3.5 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="gradient-border-btn inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-semibold text-white"
          >
            <Shield className="h-4 w-4" />
            {authMode === 'register' ? 'Register Account' : 'Sign In'}
          </button>
        </form>
      )}
    </div>
  );
}
