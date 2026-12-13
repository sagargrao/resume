# ResumeAI — Autonomous AI Resume Analyzer Agent

A production-quality, task-specific **AI Resume Analyzer Agent** built with **React, Vite, Tailwind CSS, Recharts, FastAPI, PyMuPDF, RapidOCR, ReportLab, and MySQL**.

Unlike a generic chatbot, **ResumeAI** executes an autonomous **8-stage analysis pipeline** without requiring the user to write prompts.

---

## Key Features

- **Custom-Trained ML Classifier + Pretrained Semantic Matcher**:
  - **Trained Classifier (`ml/train.py`)**: TF-IDF + Logistic Regression / Calibrated LinearSVC trained on `datasets/train/` to classify resumes into 10 engineering & data job categories.
  - **Pretrained Semantic Matcher (`ml/matching.py`)**: Uses pretrained `sentence-transformers/all-MiniLM-L6-v2` embeddings (not trained from scratch) + skill taxonomy to compute semantic similarity and matched/missing/related skills.
  - **Graceful LLM Fallback**: External LLMs (Gemini / Ollama / OpenAI) provide optional natural-language enrichment; if unavailable (e.g., Gemini `403` error), the system automatically completes analysis using the ML model and deterministic rubric.
  - See [ML_ARCHITECTURE.md](ML_ARCHITECTURE.md) for full ML architecture, dataset details, and viva notes.
- **Autonomous 8-Stage Agent Workflow**:
  1. **Resume Input & Security Check**: PDF magic-byte validation, file-size enforcement, PyMuPDF text extraction, RapidOCR fallback for scanned PDFs, and prompt-injection isolation.
  2. **Structured Information Extraction**: Pydantic-validated JSON extraction (never fabricates missing fields).
  3. **Categorized Skill Analysis**: Classifies skills into 8 categories and distinguishes `explicit` vs. `inferred` skills.
  4. **Resume Quality & ATS Audit**: Evaluates 9 criteria including structure, clarity, grammar, project descriptions, and ATS readiness.
  5. **Job Description Matching**: Compares against predefined target roles (`Java Developer`, `Python Developer`, `Web Developer`, `Data Analyst`, `Software Engineer`) or a pasted custom JD.
  6. **Transparent 100-Point Scoring Engine**: Rubric-based scoring with per-section explanations and automatic mode adjustment when no JD is provided.
  7. **Recommendation Engine**: Tailored skills to learn, missing keywords, project/summary improvements, certifications, and learning roadmap.
  8. **Final Report & PDF Export**: Persisted in MySQL and downloadable as a formatted PDF report.
- **Configurable AI Provider**: Switch between local **Ollama**, **OpenAI**, **OpenAI-compatible APIs**, or **Google Gemini** via `.env` or the UI.
- **Premium SaaS Dashboard**: Deep-navy UI (`#080D18`) with collapsible sidebar, Recharts analytics, live agent activity polling, analysis history, and saved reports.

---

## Project Structure

```text
ai-resume-analyzer/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── schema.sql
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── database.py
│   │   │   └── security.py
│   │   ├── models/db_models.py
│   │   ├── schemas/
│   │   │   ├── analysis.py
│   │   │   └── resume.py
│   │   └── services/
│   │       ├── ai_provider.py
│   │       ├── pdf_extractor.py
│   │       ├── pdf_report.py
│   │       └── resume_agent.py
│   └── tests/test_resume_analyzer.py
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── index.html
    └── src/
        ├── App.jsx
        ├── api/client.js
        ├── components/
        │   ├── AgentActivityPanel.jsx
        │   ├── ScoreRing.jsx
        │   └── Sidebar.jsx
        └── pages/
            ├── LandingPage.jsx
            ├── DashboardPage.jsx
            ├── UploadPage.jsx
            ├── AnalysisResultsPage.jsx
            ├── HistoryPage.jsx
            ├── SettingsPage.jsx
            └── HelpPage.jsx
```

---

## Setup Instructions

### 1. MySQL Database Setup
Ensure MySQL 8.0+ is running, then run `backend/schema.sql`:
```sql
SOURCE backend/schema.sql;
```
(Tables are also auto-created on backend startup if the `resume_analyzer` database exists.)

### 2. Environment Configuration
Copy `.env.example` to `.env` in `ai-resume-analyzer/` and set your credentials:
```bash
cp .env.example .env
```
Update `DATABASE_PASSWORD`, `AI_PROVIDER` (`ollama`, `openai`, `openai_compatible`, or `gemini`), `AI_MODEL`, and `AI_API_KEY` (if using a cloud provider).
If using local Ollama, pull a model first:
```bash
ollama pull llama3.2
```

### 3. Backend Setup & Run
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 4. Dataset Preparation & ML Model Training
```powershell
# Generate clearly labelled synthetic demonstration dataset (or place your own CSV/JSON in datasets/raw/)
backend\.venv\Scripts\python.exe datasets/generate_demo_dataset.py

# Clean, split, train, and evaluate the ML model (saves artifacts to ml/artifacts/ and plots to ml/reports/)
backend\.venv\Scripts\python.exe -m ml.train
```

### 5. Frontend Setup & Run
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

### 6. Run Automated Tests
```bash
cd backend
.venv\Scripts\pytest.exe -v
```
