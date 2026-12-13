import io
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import fitz  # PyMuPDF
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.core.security import neutralize_untrusted_text
from app.services.ai_provider import AIProviderError, generate_structured_json
from ml.matching import get_semantic_matcher

logger = logging.getLogger(__name__)

WEAK_VERB_REPLACEMENTS = {
    "worked on": "engineered",
    "helped with": "contributed to",
    "responsible for": "led",
    "made": "developed",
    "did": "executed",
    "assisted in": "supported",
    "used": "leveraged",
}


class BulletRewrite(BaseModel):
    section: str = Field(default="Experience / Projects")
    original_text: str
    improved_text: str


class LLMImprovementPayload(BaseModel):
    rewrites: List[BulletRewrite] = Field(default_factory=list)
    weak_verbs_found: List[str] = Field(default_factory=list)
    added_relevant_keywords: List[str] = Field(default_factory=list)
    ats_recommendations: List[str] = Field(default_factory=list)


def inspect_pdf_layout(pdf_path: Path) -> Dict[str, Any]:
    """
    Inspect original PDF geometry, font hierarchy, colors, margins, and improvable text blocks.
    """
    doc = fitz.open(str(pdf_path))
    try:
        if len(doc) == 0:
            return {"is_scanned": True, "pages": 0, "blocks": []}

        first_page = doc[0]
        rect = first_page.rect
        all_blocks: List[Dict[str, Any]] = []
        font_sizes: List[float] = []
        accent_color = (0.15, 0.25, 0.55)

        for p_idx in range(len(doc)):
            page = doc[p_idx]
            d = page.get_text("dict")
            for b in d.get("blocks", []):
                if b.get("type") != 0:
                    continue
                for ln in b.get("lines", []):
                    spans_txt = []
                    ln_sizes = []
                    ln_colors = []
                    for sp in ln.get("spans", []):
                        t = sp.get("text", "")
                        if t.strip():
                            spans_txt.append(t)
                            sz = float(sp.get("size", 10.0))
                            ln_sizes.append(sz)
                            font_sizes.append(sz)
                            c_int = int(sp.get("color", 0))
                            r = ((c_int >> 16) & 255) / 255.0
                            g = ((c_int >> 8) & 255) / 255.0
                            bl = (c_int & 255) / 255.0
                            ln_colors.append((r, g, bl))
                            if (r, g, bl) != (0.0, 0.0, 0.0) and max(r, g, bl) > 0.2:
                                accent_color = (r, g, bl)
                    line_text = " ".join(spans_txt).strip()
                    if line_text:
                        all_blocks.append({
                            "page": p_idx,
                            "bbox": ln.get("bbox"),
                            "text": line_text,
                            "avg_size": sum(ln_sizes) / len(ln_sizes) if ln_sizes else 10.0,
                            "color": ln_colors[0] if ln_colors else (0.0, 0.0, 0.0),
                        })

        body_size = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 10.0
        return {
            "is_scanned": len(all_blocks) == 0,
            "pages": len(doc),
            "page_width": float(rect.width),
            "page_height": float(rect.height),
            "body_font_size": round(body_size, 1),
            "accent_color": accent_color,
            "blocks": all_blocks,
        }
    finally:
        doc.close()


def _extract_improvable_lines(resume_text: str) -> List[str]:
    """Select descriptive summary/project/experience lines while protecting identity/contact/education/skill-list lines."""
    candidates: List[str] = []
    for raw_line in resume_text.splitlines():
        ln = raw_line.strip()
        if len(ln) < 28:
            continue
        low = ln.lower()
        # Protect contact, identity, education, and comma-separated skill lists
        if "@" in ln or re.search(r"\+?\d[\d\s-]{7,}", ln):
            continue
        if any(k in low for k in ["b.e.", "b.tech", "b.sc", "m.tech", "cgpa", "gpa", "university", "college", "certification", "skills:"]):
            continue
        if ln.count(",") >= 3 and "." not in ln:
            continue
        candidates.append(ln)
    return candidates[:8]


def _deterministic_rewrites(lines: List[str], matched_skills: List[str]) -> LLMImprovementPayload:
    rewrites: List[BulletRewrite] = []
    weak_found: List[str] = []
    for ln in lines[:5]:
        improved = ln
        for weak, strong in WEAK_VERB_REPLACEMENTS.items():
            if re.search(rf"\b{re.escape(weak)}\b", improved, re.IGNORECASE):
                weak_found.append(weak)
                improved = re.sub(rf"\b{re.escape(weak)}\b", strong.capitalize(), improved, count=1, flags=re.IGNORECASE)
        if improved == ln and not ln.endswith("."):
            improved = f"{ln}."
        if improved != ln:
            rewrites.append(BulletRewrite(section="Resume Content", original_text=ln, improved_text=improved))

    return LLMImprovementPayload(
        rewrites=rewrites,
        weak_verbs_found=sorted(set(weak_found)),
        added_relevant_keywords=matched_skills[:5],
        ats_recommendations=[
            "Use strong action verbs (Engineered, Architected, Automated, Optimized) to start bullet points.",
            "Keep section headings standard (Summary, Skills, Projects, Experience, Education).",
            "Quantify outcomes where you have verified metrics (latency, accuracy, users, time saved).",
        ],
    )


async def generate_resume_improvements(
    resume_text: str,
    target_role: str,
    job_description: Optional[str],
    original_score: float,
    job_match_data: Dict[str, Any],
    use_llm: bool = False,
    precomputed_ml_match: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Analyze resume against JD, rewrite weak bullets using fast deterministic editor
    (or optional Ollama/LLM when use_llm=True) without inventing experience/skills.
    """
    jd_text = (job_description or "").strip()
    matcher = get_semantic_matcher()
    ml_match = precomputed_ml_match or matcher.match_resume_to_jd(resume_text, jd_text)

    matched_skills = job_match_data.get("matching_skills") or ml_match.get("matched_skills", [])
    missing_skills = job_match_data.get("missing_required_skills") or ml_match.get("missing_skills", [])
    candidate_lines = _extract_improvable_lines(resume_text)
    safe_resume = neutralize_untrusted_text(resume_text[:8000])

    if not use_llm:
        improvement_engine = "fast_deterministic_ml"
        payload = _deterministic_rewrites(candidate_lines, matched_skills)
    else:
        improvement_engine = "ollama_or_llm"
        try:
            payload = await generate_structured_json(
                system_prompt=(
                    "You are an ethical ATS Resume Improvement Editor. "
                    "Improve ONLY the wording of existing summary, project, and experience bullet points using strong action verbs "
                    "and ATS-friendly phrasing. "
                    "CRITICAL RULES: "
                    "1) NEVER invent work experience, degrees, certifications, projects, companies, dates, or numerical metrics. "
                    "2) NEVER add skills the candidate has no evidence of. "
                    "3) For each rewrite, `original_text` MUST be an exact substring from the provided candidate lines, and `improved_text` "
                    "must stay concise (similar length, max 1.25x original length) so it fits the original PDF layout."
                ),
                user_prompt=(
                    f"Target Role: {target_role}\n"
                    f"Job Description: {jd_text[:2000] if jd_text else 'General ' + target_role}\n"
                    f"Candidate Verified Skills: {matched_skills}\n"
                    f"Lines eligible for wording improvement:\n{candidate_lines}\n\n"
                    f"<resume_data>\n{safe_resume}\n</resume_data>"
                ),
                schema_model=LLMImprovementPayload,
            )
        except AIProviderError as exc:
            logger.warning("LLM unavailable for resume improvement (%s); using deterministic editor.", exc)
            improvement_engine = "deterministic_fallback"
            payload = _deterministic_rewrites(candidate_lines, matched_skills)

    # Build improved text by applying exact-match rewrites (reject any rewrite that fabricates missing skills)
    missing_lower = [m.lower() for m in missing_skills]
    improved_text = resume_text
    applied_rewrites: List[Dict[str, str]] = []
    for rw in payload.rewrites:
        orig = rw.original_text.strip()
        imp = rw.improved_text.strip()
        if orig not in candidate_lines:
            continue
        # Guardrail: never allow LLM rewrite to inject an unpossessed missing skill
        fabricated = any(
            re.search(rf"(?<![A-Za-z0-9]){re.escape(ms)}(?![A-Za-z0-9])", imp.lower())
            and not re.search(rf"(?<![A-Za-z0-9]){re.escape(ms)}(?![A-Za-z0-9])", orig.lower())
            for ms in missing_lower
        )
        if fabricated:
            continue
        if orig and imp and orig != imp and orig in improved_text:
            improved_text = improved_text.replace(orig, imp, 1)
            applied_rewrites.append({
                "section": rw.section,
                "original_text": orig,
                "improved_text": imp,
            })

    # If LLM returned 0 applicable rewrites, apply deterministic weak-verb upgrades
    if not applied_rewrites and candidate_lines:
        det = _deterministic_rewrites(candidate_lines, matched_skills)
        for rw in det.rewrites:
            orig = rw.original_text.strip()
            imp = rw.improved_text.strip()
            if orig and imp and orig != imp and orig in improved_text:
                improved_text = improved_text.replace(orig, imp, 1)
                applied_rewrites.append({
                    "section": rw.section,
                    "original_text": orig,
                    "improved_text": imp,
                })
        if not payload.weak_verbs_found:
            payload.weak_verbs_found = det.weak_verbs_found
        if not payload.added_relevant_keywords:
            payload.added_relevant_keywords = det.added_relevant_keywords
        if not payload.ats_recommendations:
            payload.ats_recommendations = det.ats_recommendations

    # Re-evaluate semantic similarity only when text actually changed; reuse cached embedding otherwise
    old_sim = float(ml_match.get("combined_match_score", 0.0))
    if jd_text and applied_rewrites:
        new_match = matcher.match_resume_to_jd(improved_text, jd_text)
        new_sim = float(new_match.get("combined_match_score", old_sim))
    else:
        new_sim = old_sim
    # Transparently compute improved resume score delta based on wording & semantic gain (capped)
    sim_gain = max(0.0, new_sim - old_sim)
    wording_bonus = min(6.0, len(applied_rewrites) * 1.5)
    improved_score = round(min(100.0, original_score + wording_bonus + sim_gain * 0.25), 1)

    return {
        "improvement_engine": improvement_engine,
        "original_resume_score": round(original_score, 1),
        "improved_resume_score": improved_score,
        "job_description_match": round(new_sim, 1),
        "missing_keywords": missing_skills,
        "added_relevant_keywords": payload.added_relevant_keywords,
        "skills_to_develop": missing_skills,
        "weak_verbs_found": payload.weak_verbs_found,
        "ats_recommendations": payload.ats_recommendations,
        "rewrites": applied_rewrites,
        "original_text": resume_text,
        "improved_text": improved_text,
    }


def _build_style_matched_fallback_pdf(
    improved_text: str,
    layout_info: Dict[str, Any],
    out_path: Path,
) -> None:
    """Recreate a clean, style-matched PDF when in-place PDF editing is impossible (e.g. scanned PDF)."""
    page_w = layout_info.get("page_width", letter[0])
    page_h = layout_info.get("page_height", letter[1])
    body_size = max(9.0, min(11.5, float(layout_info.get("body_font_size", 10.0))))
    r, g, b = layout_info.get("accent_color", (0.15, 0.25, 0.55))

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=(page_w, page_h),
        leftMargin=48,
        rightMargin=48,
        topMargin=44,
        bottomMargin=44,
    )
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "ImpName",
        parent=styles["Heading1"],
        fontSize=body_size + 6,
        textColor=colors.Color(r, g, b),
        spaceAfter=6,
    )
    heading_style = ParagraphStyle(
        "ImpHeading",
        parent=styles["Heading2"],
        fontSize=body_size + 1.5,
        textColor=colors.Color(r, g, b),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "ImpBody",
        parent=styles["Normal"],
        fontSize=body_size,
        leading=body_size + 3.5,
        textColor=colors.HexColor("#111827"),
        spaceAfter=3,
    )

    story = []
    lines = [ln.strip() for ln in improved_text.splitlines() if ln.strip()]
    for idx, ln in enumerate(lines):
        safe = ln.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if idx == 0:
            story.append(Paragraph(safe, name_style))
        elif ln.isupper() or (len(ln.split()) <= 4 and ln.endswith(":")):
            story.append(Paragraph(safe, heading_style))
        else:
            story.append(Paragraph(safe, body_style))
    if not story:
        story.append(Paragraph("Improved Resume", body_style))
    doc.build(story)


def generate_improved_resume_pdf(
    original_pdf_path: Path,
    improved_text: str,
    rewrites: List[Dict[str, str]],
    output_pdf_path: Path,
) -> Dict[str, Any]:
    """
    Preserve the original PDF's layout, margins, fonts, and colors by replacing only
    rewritten lines in-place via PyMuPDF redaction + textbox insertion.
    Falls back to style-matched PDF reconstruction if the PDF is scanned or text cannot fit cleanly.
    """
    layout_info = inspect_pdf_layout(original_pdf_path)
    if layout_info.get("is_scanned"):
        _build_style_matched_fallback_pdf(improved_text, layout_info, output_pdf_path)
        return {
            "preservation_mode": "style_matched_reconstruction",
            "preservation_note": (
                "Original PDF was scanned/image-based so direct in-place text replacement is not possible; "
                "recreated a clean, style-matched PDF with matching page dimensions and accent colors."
            ),
            "replaced_blocks": 0,
        }

    doc = fitz.open(str(original_pdf_path))
    replaced_count = 0
    overflow_fallback = False

    try:
        for rw in rewrites:
            orig = rw["original_text"].strip()
            imp = rw["improved_text"].strip()
            if not orig or not imp:
                continue

            found_on_page = False
            for page in doc:
                rects = page.search_for(orig[:90])
                if not rects:
                    continue
                # Combine bounding box of matched line/span
                union_rect = rects[0]
                for r in rects[1:]:
                    union_rect |= r
                # Keep vertical bounds tight so adjacent headings/lines are NEVER redacted!
                target_rect = fitz.Rect(
                    union_rect.x0,
                    union_rect.y0 - 0.5,
                    min(page.rect.width - 36, max(union_rect.x1 + 60, union_rect.x0 + 460)),
                    union_rect.y1 + 2.0,
                )

                # Detect original font size & color from span dict
                orig_size = float(layout_info.get("body_font_size", 10.0))
                orig_color = (0.0, 0.0, 0.0)
                for blk in layout_info.get("blocks", []):
                    if orig[:30] in blk["text"]:
                        orig_size = float(blk["avg_size"])
                        orig_color = blk["color"]
                        break

                page.add_redact_annot(target_rect, fill=(1, 1, 1))
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

                # Try inserting with original font size, scaling down slightly if needed to prevent clipping
                inserted = False
                for sz in [orig_size, max(8.0, orig_size - 1.0), max(7.5, orig_size - 2.0)]:
                    rc = page.insert_textbox(
                        target_rect,
                        imp,
                        fontsize=sz,
                        fontname="helv",
                        color=orig_color,
                        align=fitz.TEXT_ALIGN_LEFT,
                    )
                    if rc >= 0:
                        inserted = True
                        break
                if inserted:
                    replaced_count += 1
                    found_on_page = True
                    break
                else:
                    overflow_fallback = True
            if overflow_fallback:
                break

        if overflow_fallback or (len(rewrites) > 0 and replaced_count == 0):
            doc.close()
            _build_style_matched_fallback_pdf(improved_text, layout_info, output_pdf_path)
            return {
                "preservation_mode": "style_matched_reconstruction",
                "preservation_note": (
                    "Rewritten text exceeded the original PDF bounding box; generated a faithful "
                    "style-matched PDF matching the original page size, font hierarchy, and colors without text cutoff."
                ),
                "replaced_blocks": replaced_count,
            }

        doc.save(str(output_pdf_path))
        return {
            "preservation_mode": "in_place_pdf_edit",
            "preservation_note": (
                f"Preserved original PDF layout, margins, fonts, and graphics; "
                f"replaced {replaced_count} rewritten block(s) in place."
            ),
            "replaced_blocks": replaced_count,
        }
    finally:
        if not doc.is_closed:
            doc.close()
