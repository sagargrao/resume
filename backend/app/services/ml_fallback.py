import re
from typing import Any, Dict, List

from app.schemas.analysis import (
    CategorizedSkill,
    EducationEntry,
    ExtractedResumeInfo,
    JobMatchResult,
    ProjectEntry,
    QualityCriterion,
    RecommendationItem,
    RecommendationResult,
    ResumeQualityResult,
    SkillAnalysisResult,
)

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4}\b")

CATEGORY_MAP = {
    "Programming Languages": "Programming Languages",
    "Frontend Technologies": "Frontend Technologies",
    "Backend Technologies": "Backend Technologies",
    "Databases": "Databases",
    "Cloud & DevOps": "Cloud Technologies",
    "Data & ML": "Frameworks",
    "Security & Testing": "Development Tools",
    "Tools & Practices": "Development Tools",
    "Soft Skills": "Soft Skills",
}


def deterministic_extract_info(resume_text: str) -> ExtractedResumeInfo:
    """Extract contact info, education, projects, and certs deterministically without fabricating data."""
    lines = [ln.strip() for ln in resume_text.splitlines() if ln.strip()]
    email_match = EMAIL_RE.search(resume_text)
    phone_match = PHONE_RE.search(resume_text)

    # First non-empty line without email/phone/section keyword is typically candidate name
    full_name = None
    if lines:
        first = lines[0]
        if len(first.split()) <= 5 and not EMAIL_RE.search(first) and "resume" not in first.lower():
            full_name = first

    education: List[EducationEntry] = []
    for ln in lines:
        if any(deg in ln.lower() for deg in ["b.e", "b.tech", "b.sc", "m.tech", "m.sc", "bachelor", "master", "mca", "bca"]):
            education.append(EducationEntry(degree=ln[:120]))

    projects: List[ProjectEntry] = []
    in_projects = False
    for ln in lines:
        low = ln.lower()
        if low.startswith("project"):
            in_projects = True
            continue
        if in_projects and any(low.startswith(h) for h in ["internship", "experience", "education", "certification", "achievement", "skill"]):
            in_projects = False
        elif in_projects and len(ln) > 8:
            projects.append(ProjectEntry(title=ln[:120], description=ln))

    certs: List[str] = []
    for ln in lines:
        if "certif" in ln.lower() and len(ln) > 12:
            certs.append(ln[:160])

    return ExtractedResumeInfo(
        full_name=full_name,
        email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0) if phone_match else None,
        location=None,
        career_objective_or_summary=None,
        education=education[:4],
        technical_skills=[],
        soft_skills=[],
        projects=projects[:6],
        internships=[],
        work_experience=[],
        certifications=certs[:5],
        achievements=[],
    )


def deterministic_skill_analysis(ml_match_data: Dict[str, Any]) -> SkillAnalysisResult:
    skills = []
    for s in ml_match_data.get("resume_skills", []):
        mapped_cat = CATEGORY_MAP.get(s.get("category", ""), "Development Tools")
        skills.append(
            CategorizedSkill(
                skill_name=s["skill_name"],
                category=mapped_cat,
                source_type="explicit",
                evidence="Matched in resume text via ML skill taxonomy.",
            )
        )
    return SkillAnalysisResult(
        skills=skills,
        summary=f"Extracted {len(skills)} explicit skills via deterministic ML taxonomy.",
    )


def deterministic_quality_analysis(extracted: ExtractedResumeInfo, skill_res: SkillAnalysisResult, resume_text: str) -> ResumeQualityResult:
    has_contact = bool(extracted.email or extracted.phone)
    has_edu = len(extracted.education) > 0
    has_proj = len(extracted.projects) > 0
    has_skills = len(skill_res.skills) >= 3
    word_count = len(resume_text.split())

    ats_score = 45.0
    if has_contact:
        ats_score += 15.0
    if has_edu:
        ats_score += 12.0
    if has_proj:
        ats_score += 13.0
    if has_skills:
        ats_score += 10.0
    if 150 <= word_count <= 900:
        ats_score += 5.0

    strengths = []
    weaknesses = []
    if has_contact:
        strengths.append("Contact information is present and machine-readable.")
    else:
        weaknesses.append("Missing email or phone contact details.")
    if has_skills:
        strengths.append(f"Identified {len(skill_res.skills)} explicit technical/soft skills.")
    else:
        weaknesses.append("Very few recognized technical skills detected; add a dedicated Skills section.")
    if has_proj:
        strengths.append(f"Includes {len(extracted.projects)} project entry/entries.")
    else:
        weaknesses.append("No clear Projects section detected; include 2-3 technical projects with outcomes.")

    criteria = [
        QualityCriterion(
            criterion="Resume structure",
            score_out_of_10=8.0 if (has_edu and has_skills) else 5.5,
            status="strong" if (has_edu and has_skills) else "moderate",
            feedback="Evaluated via section header presence and readability.",
        ),
        QualityCriterion(
            criterion="Project descriptions",
            score_out_of_10=7.5 if has_proj else 4.0,
            status="strong" if has_proj else "needs_improvement",
            feedback="Projects detected in resume." if has_proj else "Add clear project titles and tech stacks.",
        ),
        QualityCriterion(
            criterion="Education presentation",
            score_out_of_10=8.0 if has_edu else 4.0,
            status="strong" if has_edu else "needs_improvement",
            feedback="Education entry detected." if has_edu else "Add degree, institution, and graduation year.",
        ),
        QualityCriterion(
            criterion="Contact information",
            score_out_of_10=9.0 if has_contact else 2.0,
            status="strong" if has_contact else "needs_improvement",
            feedback="Email/phone found." if has_contact else "Include a professional email and phone number.",
        ),
    ]

    return ResumeQualityResult(
        ats_compatibility_score=round(min(100.0, ats_score), 1),
        ats_assessment="Evaluated using deterministic ML fallback (contact, sections, skills density, and length).",
        criteria=criteria,
        strengths=strengths,
        weaknesses=weaknesses,
    )


def deterministic_job_match(
    target_role: str,
    has_jd: bool,
    ml_match_data: Dict[str, Any],
    extracted: ExtractedResumeInfo,
) -> JobMatchResult:
    matched = ml_match_data.get("matched_skills", [])
    missing = ml_match_data.get("missing_skills", [])
    related = ml_match_data.get("related_skills", [])
    combined = float(ml_match_data.get("combined_match_score", 0.0))
    kw_cov = float(ml_match_data.get("skill_coverage_percentage", 0.0))

    return JobMatchResult(
        has_job_description=has_jd,
        target_role=target_role,
        match_percentage=combined,
        matching_skills=matched,
        missing_required_skills=missing,
        partially_matching_skills=related,
        relevant_experience_assessment=f"Detected {len(extracted.projects)} project(s) via ML fallback parser.",
        education_requirement_assessment="Verified against extracted education lines." if extracted.education else "Education section not clearly detected.",
        keyword_coverage_percentage=kw_cov,
        explanation=(
            f"Computed via {ml_match_data.get('matching_mode', 'ml_matcher')} "
            f"(semantic similarity: {ml_match_data.get('semantic_similarity_score', 0)}%, "
            f"skill coverage: {kw_cov}%)."
        ),
    )


def deterministic_recommendations(target_role: str, job_match: JobMatchResult, quality: ResumeQualityResult) -> RecommendationResult:
    recs: List[RecommendationItem] = []
    if job_match.missing_required_skills:
        recs.append(
            RecommendationItem(
                category="Skills to Learn",
                priority="high",
                recommendation=f"Build hands-on proficiency in missing {target_role} skills: {', '.join(job_match.missing_required_skills[:5])}.",
                rationale="Identified as missing relative to target role / job description.",
            )
        )
        recs.append(
            RecommendationItem(
                category="Missing Keywords",
                priority="medium",
                recommendation=f"Include exact terminology for {', '.join(job_match.missing_required_skills[:4])} in your Skills or Projects sections if you have used them.",
                rationale="Improves keyword coverage in automated screening.",
            )
        )
    for wk in quality.weaknesses[:3]:
        recs.append(
            RecommendationItem(
                category="Project Improvements",
                priority="medium",
                recommendation=wk,
                rationale="Detected during resume structure and completeness audit.",
            )
        )

    roadmap = [
        f"Review core fundamentals for {target_role}.",
        f"Learn priority missing skills: {', '.join(job_match.missing_required_skills[:3]) or 'testing & deployment'}.",
        "Build and document 1-2 portfolio projects with measurable outcomes.",
        "Refine resume formatting, contact header, and project bullet points.",
    ]
    return RecommendationResult(recommendations=recs, learning_roadmap=roadmap)
