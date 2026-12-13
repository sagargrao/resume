# ResumeAI — Cloud Deployment Guide

## 1. Deployment Architecture

```text
User Browser
   │
   ▼
Vercel (React + Vite SPA)  ── VITE_API_BASE_URL ──▶  Backend API (HuggingFace Spaces Docker / Render)
                                                            │
                                    ┌───────────────────────┼───────────────────────┐
                                    ▼                       ▼                       ▼
                          Local ML Engine         Managed MySQL 8.0        Optional LLM Provider
                     (LogisticRegression +       (Aiven / TiDB Cloud      (Gemini API or Secured
                      all-MiniLM-L6-v2)           with SSL/TLS)            Tunnelled Ollama)
```

---

## 2. Free-Tier Hosting Evaluation & Resource Reality

| Component | Recommended Free Provider | Specs / Limits | Notes |
|---|---|---|---|
| **Frontend** | **Vercel (Hobby Free)** | Global CDN, automatic Git deploys | Root directory: `frontend`, Build: `npm run build`, Output: `dist` |
| **Backend (Full ML)** | **Hugging Face Spaces (Docker SDK, Free)** | **16 GB RAM, 2 vCPU** | Easily runs FastAPI + PyTorch + `all-MiniLM-L6-v2` + RapidOCR + `LogisticRegression` |
| **Backend (Alt)** | **Render (Free Web Service)** | **512 MB RAM**, spins down on idle | Tight for PyTorch + SentenceTransformer (~450–650 MB); use `render.yaml` |
| **Database** | **Aiven for MySQL (Free)** or **TiDB Cloud Serverless (Free)** | Managed MySQL 8.0 compatible, SSL required | Set `DATABASE_URL` and `DATABASE_SSL=true` |
| **Ollama LLM** | **Not supported on free PaaS** | Needs 1.5–2 GB RAM + 1 GB disk | Free cloud tiers cannot host Ollama; local ML handles core analysis in <0.5s, with optional Gemini API or secured self-hosted Ollama (`OLLAMA_BASE_URL`) |

---

## 3. Database Migration Steps (Managed MySQL)
1. Create a free MySQL database (`resume_analyzer`) in **Aiven** or **TiDB Cloud**.
2. Run [backend/schema.sql](backend/schema.sql) and [backend/migrations/002_add_ml_tables.sql](backend/migrations/002_add_ml_tables.sql) against your cloud MySQL instance (or let FastAPI auto-create tables on startup via `init_db()`).
3. Set `DATABASE_URL=mysql+pymysql://<user>:<pass>@<host>:<port>/resume_analyzer?charset=utf8mb4` and `DATABASE_SSL=true` in your backend environment variables.

---

## 4. Deploy Frontend to Vercel
1. Go to [vercel.com/new](https://vercel.com/new) and import `https://github.com/sagargrao/resume`.
2. Set **Root Directory** to `frontend`.
3. Add Environment Variable: `VITE_API_BASE_URL=https://<your-backend-url>`
4. Click **Deploy**.

## 5. Deploy Backend (Render Blueprint or Docker)
- **Option A (Render)**: Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint** → select `sagargrao/resume` (uses [render.yaml](render.yaml)) and set `DATABASE_URL`, `AI_API_KEY`, and `CORS_ORIGINS=https://<your-vercel-domain>.vercel.app`.
- **Option B (Hugging Face Spaces — 16 GB RAM Free)**: Create a new Docker Space, push/sync `backend/Dockerfile` + `ml/` + `backend/`, and set the same environment variables in Space Settings.

---

## 6. Local Full-Stack Docker Testing
```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000/api/health`
- MySQL: `localhost:3306`

---

## 7. CI/CD (GitHub Actions)
[.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml) runs on every push to `main` and `dev`:
1. Runs `pytest -v` on `backend/`.
2. Runs `npm ci && npm run build` on `frontend/`.
3. On `main`, triggers `RENDER_DEPLOY_HOOK_URL` and `VERCEL_DEPLOY_HOOK_URL` if configured in GitHub Repository Secrets.
