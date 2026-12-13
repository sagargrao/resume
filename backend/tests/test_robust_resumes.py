import io
from pathlib import Path

import pytest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

from app.services.pdf_extractor import extract_text_from_pdf
from ml.matching import get_semantic_matcher
from ml.predict import get_classifier_service


def _make_two_column_table_pdf(path: Path) -> None:
    doc = SimpleDocTemplate(str(path), pagesize=letter)
    styles = getSampleStyleSheet()
    data = [
        [
            Paragraph("<b>PRIYA SHARMA</b><br/>priya@example.com<br/>Skills: React, TypeScript, Next.js, Tailwind CSS, Vite", styles["Normal"]),
            Paragraph("<b>PROJECTS</b><br/>1. Design System in React & TypeScript.<br/>2. Accessible SaaS Dashboard with Jest tests.", styles["Normal"]),
        ]
    ]
    t = Table(data, colWidths=[250, 270])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    doc.build([Paragraph("Frontend Developer Resume", styles["Heading2"]), t])


def _make_multipage_pdf(path: Path, lines: list[str]) -> None:
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 750
    for ln in lines:
        c.drawString(45, y, ln)
        y -= 18
        if y < 60:
            c.showPage()
            y = 750
    c.save()


@pytest.mark.parametrize(
    "profile_name,resume_text,expected_role",
    [
        ("Fresh graduate", "B.E. Computer Science Fresher. Skills: Data Structures, Algorithms, C++, Java, Python, Git, SQL.", "Software Engineer"),
        ("Experienced developer", "Senior Software Engineer with 5+ years in System Design, C++, Python, Algorithms, Unit Testing, Linux.", "Software Engineer"),
        ("Java developer", "Java Developer skilled in Java, Spring Boot, Hibernate, JPA, Maven, JUnit, MySQL, Microservices.", "Java Developer"),
        ("Python developer", "Python Developer skilled in Python, FastAPI, Django, Flask, Pytest, SQLAlchemy, PostgreSQL, Celery.", "Python Developer"),
        ("Frontend developer", "Frontend Developer skilled in React, TypeScript, Next.js, Tailwind CSS, Redux, Vite, Jest, Accessibility.", "Frontend Developer"),
        ("Backend developer", "Backend Developer skilled in FastAPI, Node.js, PostgreSQL, Redis, GraphQL, Docker, Microservices, JWT.", "Backend Developer"),
        ("Data scientist", "Data Scientist skilled in Python, R, Pandas, NumPy, Scikit-learn, Statistics, Hypothesis Testing, A/B Testing.", "Data Scientist"),
        ("DevOps engineer", "DevOps Engineer skilled in Docker, Kubernetes, Terraform, AWS, CI/CD, GitHub Actions, Prometheus, Grafana.", "DevOps Engineer"),
        ("Cybersecurity analyst", "Cybersecurity Analyst skilled in SIEM, Splunk, Wireshark, Nmap, OWASP Top 10, Burp Suite, Penetration Testing.", "Cybersecurity Analyst"),
        ("ML engineer", "Machine Learning Engineer skilled in PyTorch, TensorFlow, Transformers, NLP, MLflow, ONNX, Computer Vision.", "Machine Learning Engineer"),
    ],
)
def test_10_role_profiles_classification(profile_name, resume_text, expected_role):
    clf = get_classifier_service()
    clf.load()
    pred = clf.predict(resume_text)
    assert pred["predicted_category"] == expected_role, f"Failed for {profile_name}: got {pred['predicted_category']}"


def test_table_and_multipage_pdf_layouts(tmp_path):
    table_pdf = tmp_path / "table_layout.pdf"
    _make_two_column_table_pdf(table_pdf)
    res_table = extract_text_from_pdf(table_pdf, enable_ocr=False)
    assert "PRIYA SHARMA" in res_table.text
    assert "TypeScript" in res_table.text

    multi_pdf = tmp_path / "multipage.pdf"
    lines = ["Experienced Backend Developer"] + [f"Project {i}: Built FastAPI & PostgreSQL service." for i in range(60)]
    _make_multipage_pdf(multi_pdf, lines)
    res_multi = extract_text_from_pdf(multi_pdf, enable_ocr=False)
    assert res_multi.page_count >= 2
    assert "PostgreSQL" in res_multi.text


def test_unusual_skills_missing_sections_and_required_vs_preferred_jd():
    matcher = get_semantic_matcher()
    matcher.load()

    resume = "Skills: C++, C#, Next.js, OWASP Top 10, Scikit-learn. 2 years experience building APIs."
    jd = (
        "Required: C++, Next.js, Docker. 2+ years experience.\n"
        "Preferred: Scikit-learn, Kubernetes."
    )
    out = matcher.match_resume_to_jd(resume, jd)
    assert "C++" in out["matched_skills"]
    assert "Next.js" in out["matched_skills"]
    assert "Docker" in out["missing_skills"]
    assert "Scikit-learn" in out["preferred_skills_matched"]
    assert out["experience_relevance_score"] == 100.0

    # Missing sections resume should still run cleanly without crashing
    minimal = matcher.match_resume_to_jd("Just a short paragraph with no headings.", jd)
    assert minimal["combined_match_score"] >= 0.0
