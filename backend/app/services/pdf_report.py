import io
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _safe_str(val: Any, fallback: str = "Not provided") -> str:
    if val is None or val == "":
        return fallback
    return str(val).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generate_analysis_pdf_report(
    analysis_id: int,
    target_role: str,
    overall_score: float,
    job_match_score: float,
    report: Dict[str, Any],
) -> bytes:
    """Generate a structured, downloadable PDF report from the completed analysis JSON."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=f"ResumeAI Report #{analysis_id}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#4338CA"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyTextCustom",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )

    story = []
    overview = report.get("candidate_overview", {})
    quality = report.get("quality_analysis", {})
    job_match = report.get("job_match", {})
    scoring = report.get("scoring", {})
    skill_analysis = report.get("skill_analysis", {})
    recs = report.get("recommendations", {})

    story.append(Paragraph("ResumeAI — AI Resume Analysis Report", title_style))
    story.append(
        Paragraph(
            f"Report ID: #{analysis_id} &nbsp;|&nbsp; Target Role: <b>{_safe_str(target_role)}</b>",
            subtitle_style,
        )
    )

    # Score Summary Table
    score_table = Table(
        [
            ["Overall Resume Score", "Job Match Score", "ATS Compatibility"],
            [
                f"{overall_score:.1f} / 100",
                f"{job_match_score:.1f}%",
                f"{quality.get('ats_compatibility_score', 0):.0f} / 100",
            ],
        ],
        colWidths=[2.2 * inch, 2.2 * inch, 2.2 * inch],
    )
    score_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#312E81")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 1), (-1, 1), 13),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#0F172A")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(score_table)
    story.append(Spacer(1, 10))

    # Candidate Overview
    story.append(Paragraph("1. Candidate Overview", section_style))
    story.append(Paragraph(f"<b>Name:</b> {_safe_str(overview.get('full_name'))}", body_style))
    story.append(
        Paragraph(
            f"<b>Email:</b> {_safe_str(overview.get('email'))} &nbsp;|&nbsp; "
            f"<b>Phone:</b> {_safe_str(overview.get('phone'))} &nbsp;|&nbsp; "
            f"<b>Location:</b> {_safe_str(overview.get('location'))}",
            body_style,
        )
    )
    if overview.get("career_objective_or_summary"):
        story.append(Paragraph(f"<b>Summary:</b> {_safe_str(overview.get('career_objective_or_summary'))}", body_style))

    # Section-wise Scoring
    story.append(Paragraph("2. Section-Wise Score Breakdown", section_style))
    sec_rows = [["Section", "Score", "Explanation"]]
    for sec in scoring.get("section_scores", []):
        sec_rows.append(
            [
                _safe_str(sec.get("section")),
                f"{sec.get('score', 0)} / {sec.get('max_score', 0)}",
                Paragraph(_safe_str(sec.get("explanation")), body_style),
            ]
        )
    sec_table = Table(sec_rows, colWidths=[1.8 * inch, 0.9 * inch, 3.9 * inch])
    sec_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(sec_table)

    # Skills & Gaps
    story.append(Paragraph("3. Detected Skills & Skill Gaps", section_style))
    detected_names = [s.get("skill_name", "") for s in skill_analysis.get("skills", []) if s.get("skill_name")]
    story.append(
        Paragraph(
            f"<b>Detected Skills ({len(detected_names)}):</b> {_safe_str(', '.join(detected_names), 'None detected')}",
            body_style,
        )
    )
    missing = job_match.get("missing_required_skills", [])
    story.append(
        Paragraph(
            f"<b>Missing Required Skills ({len(missing)}):</b> {_safe_str(', '.join(missing), 'None')}",
            body_style,
        )
    )

    # Strengths & Weaknesses
    story.append(Paragraph("4. Strengths & Weaknesses", section_style))
    for st in quality.get("strengths", []):
        story.append(Paragraph(f"• <b>Strength:</b> {_safe_str(st)}", body_style))
    for wk in quality.get("weaknesses", []):
        story.append(Paragraph(f"• <b>Weakness:</b> {_safe_str(wk)}", body_style))

    # Recommendations
    story.append(Paragraph("5. Improvement Recommendations", section_style))
    for rec in recs.get("recommendations", []):
        story.append(
            Paragraph(
                f"• [{_safe_str(rec.get('priority', 'medium')).upper()}] "
                f"<b>{_safe_str(rec.get('category'))}:</b> {_safe_str(rec.get('recommendation'))}",
                body_style,
            )
        )

    # Learning Roadmap
    roadmap = recs.get("learning_roadmap", [])
    if roadmap:
        story.append(Paragraph("6. Suggested Learning Roadmap", section_style))
        for idx, step in enumerate(roadmap, 1):
            story.append(Paragraph(f"{idx}. {_safe_str(step)}", body_style))

    # Disclaimer
    story.append(Spacer(1, 10))
    disclaimer = scoring.get(
        "disclaimer",
        "This report is an AI-assisted educational evaluation and is not a guarantee of hiring.",
    )
    story.append(Paragraph(f"<i>Disclaimer: {_safe_str(disclaimer)}</i>", subtitle_style))

    doc.build(story)
    return buffer.getvalue()
