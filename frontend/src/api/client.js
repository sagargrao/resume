const _rawApiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const API_BASE = _rawApiBase
  ? (_rawApiBase.endsWith('/api') ? _rawApiBase : `${_rawApiBase}/api`)
  : '/api';

function getAuthHeaders() {
  const token = localStorage.getItem('resumeai_token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handleResponse(res) {
  const contentType = res.headers.get('content-type') || '';
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    if (contentType.includes('application/json')) {
      const errData = await res.json();
      detail = errData.detail || detail;
    } else {
      const txt = await res.text();
      if (txt) detail = txt;
    }
    throw new Error(detail);
  }
  if (contentType.includes('application/json')) {
    return res.json();
  }
  return res;
}

export const api = {
  async getHealth() {
    const res = await fetch(`${API_BASE}/health`);
    return handleResponse(res);
  },

  async getDashboardStats() {
    const res = await fetch(`${API_BASE}/dashboard/stats`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },

  uploadResumeWithProgress(file, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${API_BASE}/resumes/upload`);
      const token = localStorage.getItem('resumeai_token');
      if (token) {
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
      }
      xhr.upload.onprogress = (evt) => {
        if (evt.lengthComputable && onProgress) {
          onProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };
      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText || '{}');
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(data);
          } else {
            reject(new Error(data.detail || `Upload failed (${xhr.status})`));
          }
        } catch {
          reject(new Error(`Upload failed (${xhr.status})`));
        }
      };
      xhr.onerror = () => reject(new Error('Network error while uploading resume.'));
      const formData = new FormData();
      formData.append('file', file);
      xhr.send(formData);
    });
  },

  async deleteResume(resumeId) {
    const res = await fetch(`${API_BASE}/resumes/${resumeId}`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },

  async startAnalysis({ resume_id, target_role, job_description, use_llm = false }) {
    const res = await fetch(`${API_BASE}/analysis/start`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ resume_id, target_role, job_description, use_llm }),
    });
    return handleResponse(res);
  },

  async getAnalysis(analysisId) {
    const res = await fetch(`${API_BASE}/analysis/${analysisId}`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },

  async getHistory(savedOnly = false) {
    const res = await fetch(`${API_BASE}/analysis/history?saved_only=${savedOnly}`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },

  async toggleSaveAnalysis(analysisId) {
    const res = await fetch(`${API_BASE}/analysis/${analysisId}/save`, {
      method: 'PATCH',
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },

  async deleteAnalysis(analysisId) {
    const res = await fetch(`${API_BASE}/analysis/${analysisId}`, {
      method: 'DELETE',
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },

  getReportDownloadUrl(analysisId) {
    return `${API_BASE}/analysis/${analysisId}/report`;
  },

  getImprovedResumeDownloadUrl(analysisId) {
    return `${API_BASE}/analysis/${analysisId}/improved-resume`;
  },

  async getAISettings() {
    const res = await fetch(`${API_BASE}/settings/ai`);
    return handleResponse(res);
  },

  async updateAISettings(payload) {
    const res = await fetch(`${API_BASE}/settings/ai`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async testAISettings() {
    const res = await fetch(`${API_BASE}/settings/ai/test`, { method: 'POST' });
    return handleResponse(res);
  },

  async getModelStatus() {
    const res = await fetch(`${API_BASE}/model/status`);
    return handleResponse(res);
  },

  async getModelMetrics() {
    const res = await fetch(`${API_BASE}/model/metrics`);
    return handleResponse(res);
  },

  async register(payload) {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async login(payload) {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async getMe() {
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: getAuthHeaders(),
    });
    return handleResponse(res);
  },
};
