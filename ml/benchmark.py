"""
Performance Benchmark Script for ResumeAI Optimized Pipeline.
Measures:
1. Cold vs. Warm model inference
2. Normal PDF, Large PDF, No JD, Long JD, Consecutive Uploads, and Concurrent Analyses
3. Granular per-stage timings (PDF extraction, preprocessing, classification, matching, scoring, DB save, total)
"""
import asyncio
import io
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.main import app
from app.services.resume_agent import run_resume_analysis_pipeline


def _make_pdf(lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 750
    for ln in lines:
        c.drawString(48, y, ln)
        y -= 16
        if y < 60:
            c.showPage()
            y = 750
    c.save()
    return buf.getvalue()


async def run_benchmarks() -> dict:
    normal_pdf = _make_pdf([
        "ROHAN VERMA",
        "rohan.verma@example.com | +91-9876543210 | Bengaluru, India",
        "Education: B.E. in Computer Science, VTU (2022-2026) - CGPA: 8.8",
        "Technical Skills: Python, FastAPI, Django, MySQL, PostgreSQL, React, Git, REST APIs",
        "Projects",
        "Worked on an AI Resume Screening API using FastAPI and MySQL for student resumes.",
        "Helped with building a Campus Placement Portal using React and REST APIs.",
    ])

    large_pdf = _make_pdf(
        ["EXPERIENCED ENGINEER", "senior@example.com | +91-9988776655", "Skills: Python, FastAPI, Docker, Kubernetes, PostgreSQL, Git"]
        + [f"Project {i}: Architected scalable distributed microservices with FastAPI and PostgreSQL." for i in range(180)]
    )

    long_jd = (
        "Required: Python, FastAPI, MySQL, PostgreSQL, REST APIs, Git, Data Structures, Algorithms. "
        "Preferred: Docker, Kubernetes, Pytest, CI/CD. "
        + " ".join(["Building reliable backend services and APIs."] * 60)
    )

    results = []
    with TestClient(app) as client:
        cases = [
            ("1_normal_pdf_with_jd", normal_pdf, "Python Developer", "Required: Python, FastAPI, MySQL, REST APIs, Git. Preferred: Docker, Pytest."),
            ("2_large_multipage_pdf", large_pdf, "Python Developer", "Required: Python, FastAPI, PostgreSQL, Docker."),
            ("3_normal_pdf_no_jd", normal_pdf, "Python Developer", None),
            ("4_normal_pdf_long_jd", normal_pdf, "Python Developer", long_jd),
            ("5_consecutive_cached_run", normal_pdf, "Python Developer", "Required: Python, FastAPI, MySQL, REST APIs, Git. Preferred: Docker, Pytest."),
        ]

        created_rids = []
        for name, pdf_bytes, role, jd in cases:
            t_u0 = time.perf_counter()
            up = client.post("/api/resumes/upload", files={"file": (f"{name}.pdf", pdf_bytes, "application/pdf")})
            upload_ms = round((time.perf_counter() - t_u0) * 1000.0, 2)
            rid = up.json()["resume_id"]
            created_rids.append(rid)

            t_a0 = time.perf_counter()
            st = client.post("/api/analysis/start", json={"resume_id": rid, "target_role": role, "job_description": jd, "use_llm": False})
            aid = st.json()["analysis_id"]
            await run_resume_analysis_pipeline(aid, use_llm=False)
            wall_ms = round((time.perf_counter() - t_a0) * 1000.0, 2)

            detail = client.get(f"/api/analysis/{aid}").json()
            perf = detail["report"]["performance"]
            results.append({
                "case": name,
                "upload_and_extract_ms": upload_ms,
                "analysis_wall_ms": wall_ms,
                "overall_score": detail["overall_score"],
                "job_match_score": detail["job_match_score"],
                "predicted_category": detail["report"]["ml_insights"]["predicted_category"],
                "timings_ms": perf,
            })

        # Concurrent 3-user simulation
        concurrent_rids = []
        concurrent_aids = []
        for i in range(3):
            up = client.post("/api/resumes/upload", files={"file": (f"conc_{i}.pdf", normal_pdf, "application/pdf")})
            rid = up.json()["resume_id"]
            concurrent_rids.append(rid)
            st = client.post("/api/analysis/start", json={"resume_id": rid, "target_role": "Python Developer", "job_description": "Python FastAPI MySQL", "use_llm": False})
            concurrent_aids.append(st.json()["analysis_id"])

        t_c0 = time.perf_counter()
        await asyncio.gather(*(run_resume_analysis_pipeline(aid, use_llm=False) for aid in concurrent_aids))
        conc_wall_ms = round((time.perf_counter() - t_c0) * 1000.0, 2)

        for rid in created_rids + concurrent_rids:
            client.delete(f"/api/resumes/{rid}")

    return {"cases": results, "concurrent_3_users_total_ms": conc_wall_ms}


if __name__ == "__main__":
    out = asyncio.run(run_benchmarks())
    print(json.dumps(out, indent=2))
