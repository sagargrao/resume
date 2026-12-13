import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from pathlib import Path
from app.core.config import get_settings
from app.core.database import get_session_local
from app.core.security import detect_prompt_injection, neutralize_untrusted_text
from app.models.db_models import Analysis, Recommendation, Resume, ResumeAnalysisMLResult, Skill
from app.schemas.analysis import (
    ExtractedResumeInfo,
    JobMatchResult,
    RecommendationResult,
    ResumeQualityResult,
    ScoringResult,
    SectionScore,
    SkillAnalysisResult,
)
from app.services.ai_provider import AIProviderError, generate_structured_json
from app.services.ml_fallback import (
    deterministic_extract_info,
    deterministic_job_match,
    deterministic_quality_analysis,
    deterministic_recommendations,
    deterministic_skill_analysis,
)
from app.services.resume_improver import generate_improved_resume_pdf, generate_resume_improvements
from ml.matching import get_semantic_matcher
from ml.predict import get_classifier_service

logger = logging.getLogger(__name__)

# Predefined role skill expectations used when the user does not paste a custom JD
ROLE_BENCHMARKS: Dict[str, List[str]] = {
    "Java Developer": [
        "Java", "Spring Boot", "Hibernate", "REST APIs", "SQL", "MySQL",
        "Git", "Maven", "JUnit", "Object-Oriented Programming", "Data Structures",
    ],
    "Python Developer": [
        "Python", "FastAPI", "Django", "Flask", "REST APIs", "SQL",
        "PostgreSQL", "Git", "Pytest", "Data Structures", "Docker",
    ],
    "Web Developer": [
        "HTML", "CSS", "JavaScript", "React", "TypeScript", "Node.js",
        "Tailwind CSS", "REST APIs", "Git", "SQL", "Responsive Design",
    ],
    "Data Analyst": [
        "Python", "SQL", "Excel", "Pandas", "NumPy", "Data Visualization",
        "Power BI", "Tableau", "Statistics", "Data Cleaning", "Git",
    ],
    "Software Engineer": [
        "Data Structures", "Algorithms", "Python", "Java", "C++", "Git",
        "SQL", "REST APIs", "System Design", "Testing", "Problem Solving",
    ],
}

MAX_RESUME_CHARS_FOR_LLM = 18000


def _update_stage(
    db: Session,
    analysis: Analysis,
    stage: str,
    message: str,
    status: str = "processing",
) -> None:
    analysis.analysis_status = status
    analysis.current_stage = stage
    analysis.stage_message = message
    db.commit()


def _prepare_resume_text(raw_text: str) -> tuple[str, List[str]]:
    """Neutralize delimiter tags, detect prompt injection attempts, and cap extreme lengths."""
    findings = detect_prompt_injection(raw_text)
    safe_text = neutralize_untrusted_text(raw_text)
    if len(safe_text) > MAX_RESUME_CHARS_FOR_LLM:
        half = MAX_RESUME_CHARS_FOR_LLM // 2
        safe_text = (
            f"{safe_text[:half]}\n\n"
            "[... middle portion truncated for context limit ...]\n\n"
            f"{safe_text[-half:]}"
        )
    return safe_text, findings


def _compute_transparent_scores(
    extracted: ExtractedResumeInfo,
    skill_analysis: SkillAnalysisResult,
    quality: ResumeQualityResult,
    job_match: JobMatchResult,
) -> ScoringResult:
    """
    Stage 6: Transparent, deterministic rubric-based scoring out of 100.
    - When a job description is provided:
        Skills relevance: 25
        Projects & practical experience: 20
        Education relevance: 15
        Resume structure & readability: 15
        Job-description alignment: 15
        Achievements & certifications: 10
    - When no job description is provided (general fresher assessment):
        Skills breadth & organization: 25
        Projects & practical experience: 25
        Education relevance: 15
        Resume structure & readability: 20
        Achievements & certifications: 15
    """
    has_jd = job_match.has_job_description

    explicit_tech = [s for s in skill_analysis.skills if s.category != "Soft Skills" and s.source_type == "explicit"]
    inferred_tech = [s for s in skill_analysis.skills if s.category != "Soft Skills" and s.source_type == "inferred"]
    soft_skills = [s for s in skill_analysis.skills if s.category == "Soft Skills"]

    # 1. Skills relevance (max 25)
    skill_count_score = min(15.0, len(explicit_tech) * 1.5 + len(inferred_tech) * 0.5 + min(3.0, len(soft_skills) * 1.0))
    if has_jd:
        match_ratio = job_match.match_percentage / 100.0
        skills_score = round(min(25.0, skill_count_score * 0.5 + match_ratio * 17.5), 1)
        skills_exp = (
            f"Detected {len(explicit_tech)} explicit and {len(inferred_tech)} inferred technical skills "
            f"with {job_match.match_percentage:.0f}% role/JD skill match."
        )
    else:
        categories_covered = len({s.category for s in skill_analysis.skills})
        skills_score = round(min(25.0, skill_count_score + min(10.0, categories_covered * 1.8)), 1)
        skills_exp = (
            f"Detected {len(explicit_tech)} explicit technical skills across {categories_covered} skill categories."
        )

    # 2. Projects & practical experience (20 with JD, 25 without JD)
    max_proj = 20.0 if has_jd else 25.0
    proj_count = len(extracted.projects)
    exp_count = len(extracted.internships) + len(extracted.work_experience)
    proj_quality = next((c.score_out_of_10 for c in quality.criteria if "project" in c.criterion.lower()), 5.0)
    raw_proj = min(1.0, (proj_count * 0.25 + exp_count * 0.35 + (proj_quality / 10.0) * 0.45))
    proj_score = round(raw_proj * max_proj, 1)
    proj_exp = (
        f"Found {proj_count} project(s) and {exp_count} internship/work experience entries; "
        f"project description quality rated {proj_quality:.1f}/10."
    )

    # 3. Education relevance (15)
    edu_count = len(extracted.education)
    edu_quality = next((c.score_out_of_10 for c in quality.criteria if "education" in c.criterion.lower()), 5.0)
    if edu_count == 0:
        edu_score = 3.0
        edu_exp = "No formal education entries were detected in the resume."
    else:
        edu_score = round(min(15.0, 6.0 + (edu_quality / 10.0) * 9.0), 1)
        edu_exp = f"Found {edu_count} education entry/entries; presentation rated {edu_quality:.1f}/10."

    # 4. Resume structure & readability (15 with JD, 20 without JD)
    max_struct = 15.0 if has_jd else 20.0
    struct_score = round((quality.ats_compatibility_score / 100.0) * max_struct, 1)
    struct_exp = f"ATS compatibility and readability assessed at {quality.ats_compatibility_score:.0f}/100."

    # 5. Achievements & certifications (10 with JD, 15 without JD)
    max_ach = 10.0 if has_jd else 15.0
    cert_count = len(extracted.certifications)
    ach_count = len(extracted.achievements)
    ach_ratio = min(1.0, (cert_count * 0.25 + ach_count * 0.25))
    ach_score = round(max(2.0 if (cert_count + ach_count) > 0 else 0.0, ach_ratio * max_ach), 1)
    ach_exp = f"Detected {cert_count} certification(s) and {ach_count} achievement(s)."

    section_scores: List[SectionScore] = [
        SectionScore(section="Skills Relevance", score=skills_score, max_score=25.0, explanation=skills_exp),
        SectionScore(section="Projects & Practical Experience", score=proj_score, max_score=max_proj, explanation=proj_exp),
        SectionScore(section="Education Relevance", score=edu_score, max_score=15.0, explanation=edu_exp),
        SectionScore(section="Resume Structure & Readability", score=struct_score, max_score=max_struct, explanation=struct_exp),
    ]

    if has_jd:
        jd_score = round((job_match.match_percentage / 100.0) * 15.0, 1)
        jd_exp = (
            f"Job-description match is {job_match.match_percentage:.0f}% with "
            f"{job_match.keyword_coverage_percentage:.0f}% keyword coverage."
        )
        section_scores.append(
            SectionScore(section="Job-Description Alignment", score=jd_score, max_score=15.0, explanation=jd_exp)
        )

    section_scores.append(
        SectionScore(section="Achievements & Certifications", score=ach_score, max_score=max_ach, explanation=ach_exp)
    )

    overall = round(min(100.0, sum(s.score for s in section_scores)), 1)
    return ScoringResult(
        overall_score=overall,
        scoring_mode="job_targeted" if has_jd else "general_fresher",
        section_scores=section_scores,
    )


async def run_resume_analysis_pipeline(analysis_id: int) -> None:
    """
    Execute the autonomous 8-stage AI Resume Analyzer Agent workflow for the given analysis_id.
    Updates database stage status in real time at each step.
    """
    SessionLocal = get_session_local()
    db: Session = SessionLocal()

    try:
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if not analysis:
            logger.error("Analysis %s not found.", analysis_id)
            return

        resume = db.query(Resume).filter(Resume.id == analysis.resume_id).first()
        if not resume:
            analysis.analysis_status = "failed"
            analysis.current_stage = "failed"
            analysis.error_message = "Associated resume record not found."
            db.commit()
            return

        # STAGE 1: READING RESUME & RUNNING CORE ML ENGINE
        _update_stage(db, analysis, "reading_resume", "Reading resume text, checking safety, and running ML classification...")
        safe_resume_text, injection_findings = _prepare_resume_text(resume.extracted_text)

        jd_text = (analysis.job_description or "").strip()
        has_jd = len(jd_text) >= 20
        benchmark_skills = ROLE_BENCHMARKS.get(analysis.target_role, ROLE_BENCHMARKS["Software Engineer"])

        classifier = get_classifier_service()
        ml_prediction: Dict[str, object] = {
            "predicted_category": analysis.target_role,
            "top_predictions": [],
            "model_version": "unavailable",
            "model_type": "unavailable",
        }
        if classifier.is_ready:
            try:
                ml_prediction = classifier.predict(safe_resume_text)
            except Exception as ml_exc:
                logger.warning("ML classifier inference warning: %s", ml_exc)

        matcher = get_semantic_matcher()
        ml_match_data = matcher.match_resume_to_jd(
            safe_resume_text,
            jd_text,
            role_skills_fallback=benchmark_skills,
        )

        # Try optional external LLM for natural-language extraction/explanations;
        # gracefully fall back to deterministic ML pipeline if LLM fails (e.g. Gemini 403).
        analysis_engine = "hybrid_ml_plus_llm"
        fallback_reason: Optional[str] = None

        try:
            # STAGE 2: INFORMATION EXTRACTION
            _update_stage(db, analysis, "extracting_info", "Extracting structured candidate details, education, projects, and experience...")
            extracted = await generate_structured_json(
                system_prompt=(
                    "You are a precise Resume Information Extraction Agent. "
                    "Extract ONLY facts explicitly present in the resume. "
                    "NEVER invent, guess, or fabricate missing contact details, degrees, skills, projects, or experience. "
                    "Return null for missing scalar fields and [] for missing lists."
                ),
                user_prompt=(
                    f"Extract structured information from this resume:\n\n"
                    f"<resume_data>\n{safe_resume_text}\n</resume_data>"
                ),
                schema_model=ExtractedResumeInfo,
            )

            # STAGE 3: SKILL ANALYSIS
            _update_stage(db, analysis, "identifying_skills", "Categorizing technical and soft skills and verifying evidence...")
            skill_analysis = await generate_structured_json(
                system_prompt=(
                    "You are a Skill Taxonomy Agent. Categorize every skill into one of: "
                    "'Programming Languages', 'Frontend Technologies', 'Backend Technologies', 'Databases', "
                    "'Frameworks', 'Cloud Technologies', 'Development Tools', 'Soft Skills'. "
                    "Mark source_type as 'explicit' ONLY if the skill is directly stated in the resume, "
                    "or 'inferred' if strongly evidenced by project work. Do NOT claim a skill without clear evidence."
                ),
                user_prompt=(
                    f"Extracted technical skills: {extracted.technical_skills}\n"
                    f"Extracted soft skills: {extracted.soft_skills}\n"
                    f"Resume text:\n<resume_data>\n{safe_resume_text}\n</resume_data>"
                ),
                schema_model=SkillAnalysisResult,
            )

            # STAGE 4: RESUME QUALITY ANALYSIS
            _update_stage(db, analysis, "evaluating_quality", "Evaluating resume structure, ATS compatibility, clarity, and formatting...")
            quality = await generate_structured_json(
                system_prompt=(
                    "You are a Senior Technical Recruiter & Resume Quality Auditor. "
                    "Evaluate these 9 criteria (each 0-10): Resume structure, Content clarity, Grammar and spelling, "
                    "Project descriptions, Achievement presentation, Skills organization, Education presentation, "
                    "Contact information, Formatting and readability. "
                    "Provide an honest ATS compatibility score (0-100), clear strengths, and concrete weaknesses."
                ),
                user_prompt=(
                    f"Target Role: {analysis.target_role}\n"
                    f"Extracted Info Summary: Name={extracted.full_name}, Email={extracted.email}, Phone={extracted.phone}, "
                    f"Education={len(extracted.education)}, Projects={len(extracted.projects)}, "
                    f"Internships={len(extracted.internships)}, Work={len(extracted.work_experience)}\n\n"
                    f"<resume_data>\n{safe_resume_text}\n</resume_data>"
                ),
                schema_model=ResumeQualityResult,
            )

            # STAGE 5: JOB DESCRIPTION MATCHING
            _update_stage(db, analysis, "matching_job", f"Comparing candidate profile against {analysis.target_role} requirements...")
            jd_context = (
                f"Custom Job Description:\n{jd_text}"
                if has_jd
                else f"No custom JD provided. Evaluate against standard fresher/entry-level expectations for '{analysis.target_role}' with core skills: {', '.join(benchmark_skills)}."
            )
            job_match = await generate_structured_json(
                system_prompt=(
                    "You are a Job-Role Matching Agent. Compare the candidate's actual skills, projects, and education "
                    "against the target role and job description. Do NOT confuse superficial keyword similarity with real competence. "
                    "List matching_skills, missing_required_skills, and partially_matching_skills accurately."
                ),
                user_prompt=(
                    f"Target Role: {analysis.target_role}\n"
                    f"has_job_description: {str(has_jd).lower()}\n"
                    f"{jd_context}\n\n"
                    f"Candidate Skills: {[s.skill_name for s in skill_analysis.skills]}\n"
                    f"Candidate Projects: {[p.model_dump() for p in extracted.projects]}\n"
                    f"Candidate Education: {[e.model_dump() for e in extracted.education]}\n"
                    f"Candidate Experience: {[x.model_dump() for x in (extracted.internships + extracted.work_experience)]}"
                ),
                schema_model=JobMatchResult,
            )
            job_match.has_job_description = has_jd
            job_match.target_role = analysis.target_role

            # STAGE 6: SCORING ENGINE
            _update_stage(db, analysis, "calculating_scores", "Computing transparent section-wise scores and overall rating...")
            scoring = _compute_transparent_scores(extracted, skill_analysis, quality, job_match)

            # STAGE 7: RECOMMENDATION ENGINE
            _update_stage(db, analysis, "generating_recommendations", "Generating tailored recommendations and learning roadmap...")
            recommendations = await generate_structured_json(
                system_prompt=(
                    "You are a Career & Resume Coach Agent. Generate specific, actionable recommendations grounded strictly "
                    "in the candidate's actual resume and target role. Cover: Skills to Learn, Missing Keywords, "
                    "Project Improvements, Summary Improvements, Achievement Improvements, Recommended Certifications, and Project Ideas. "
                    "NEVER advise fabricating experience or qualifications. Also provide a 4-6 step learning_roadmap."
                ),
                user_prompt=(
                    f"Target Role: {analysis.target_role}\n"
                    f"Overall Score: {scoring.overall_score}/100\n"
                    f"Missing Skills: {job_match.missing_required_skills}\n"
                    f"Weaknesses: {quality.weaknesses}\n"
                    f"Current Summary: {extracted.career_objective_or_summary}\n"
                    f"Projects: {[p.title for p in extracted.projects]}"
                ),
                schema_model=RecommendationResult,
            )

        except AIProviderError as llm_exc:
            analysis_engine = "ml_fallback_engine"
            fallback_reason = str(llm_exc)
            logger.warning("External LLM unavailable (%s). Falling back to custom ML + deterministic pipeline.", llm_exc)

            _update_stage(db, analysis, "extracting_info", "External AI unavailable; extracting structured fields via deterministic parser...")
            extracted = deterministic_extract_info(safe_resume_text)

            _update_stage(db, analysis, "identifying_skills", "Identifying skills via ML taxonomy...")
            skill_analysis = deterministic_skill_analysis(ml_match_data)

            _update_stage(db, analysis, "evaluating_quality", "Evaluating resume structure and ATS readiness...")
            quality = deterministic_quality_analysis(extracted, skill_analysis, safe_resume_text)

            _update_stage(db, analysis, "matching_job", "Running pretrained SentenceTransformer + skill-gap matching...")
            job_match = deterministic_job_match(analysis.target_role, has_jd, ml_match_data, extracted)

            _update_stage(db, analysis, "calculating_scores", "Computing transparent rubric scores...")
            scoring = _compute_transparent_scores(extracted, skill_analysis, quality, job_match)

            _update_stage(db, analysis, "generating_recommendations", "Generating ML-backed skill & improvement recommendations...")
            recommendations = deterministic_recommendations(analysis.target_role, job_match, quality)

        # STAGE 8: AI RESUME IMPROVEMENT, PDF GENERATION & FINAL REPORT
        _update_stage(db, analysis, "preparing_report", "Generating improved resume PDF and saving final report to MySQL...")

        improvement_data = await generate_resume_improvements(
            resume_text=resume.extracted_text,
            target_role=analysis.target_role,
            job_description=analysis.job_description,
            original_score=scoring.overall_score,
            job_match_data=job_match.model_dump(),
        )

        settings = get_settings()
        improved_pdf_filename = f"improved_{analysis.id}_{resume.original_filename}"
        improved_pdf_path = settings.upload_path / improved_pdf_filename
        orig_pdf_path = Path(resume.file_path)
        if orig_pdf_path.exists():
            pdf_meta = generate_improved_resume_pdf(
                original_pdf_path=orig_pdf_path,
                improved_text=improvement_data["improved_text"],
                rewrites=improvement_data["rewrites"],
                output_pdf_path=improved_pdf_path,
            )
            improvement_data["improved_pdf_path"] = str(improved_pdf_path)
            improvement_data.update(pdf_meta)

        # Clear any prior child rows if re-run
        db.query(Skill).filter(Skill.analysis_id == analysis.id).delete()
        db.query(Recommendation).filter(Recommendation.analysis_id == analysis.id).delete()

        # Persist categorized skills
        seen_skills = set()
        for sk in skill_analysis.skills:
            key = (sk.skill_name.lower(), sk.skill_status if hasattr(sk, "skill_status") else sk.source_type)
            if key not in seen_skills:
                seen_skills.add(key)
                db.add(
                    Skill(
                        analysis_id=analysis.id,
                        skill_name=sk.skill_name[:120],
                        skill_category=sk.category[:80],
                        skill_status=sk.source_type,
                    )
                )

        # Persist missing skills from job match
        for m_skill in job_match.missing_required_skills:
            db.add(
                Skill(
                    analysis_id=analysis.id,
                    skill_name=m_skill[:120],
                    skill_category="Missing Required",
                    skill_status="missing",
                )
            )

        # Persist recommendations
        for rec in recommendations.recommendations:
            db.add(
                Recommendation(
                    analysis_id=analysis.id,
                    recommendation=rec.recommendation,
                    priority=rec.priority,
                    category=rec.category,
                )
            )

        final_report = {
            "candidate_overview": extracted.model_dump(),
            "skill_analysis": skill_analysis.model_dump(),
            "quality_analysis": quality.model_dump(),
            "job_match": job_match.model_dump(),
            "scoring": scoring.model_dump(),
            "recommendations": recommendations.model_dump(),
            "resume_improvement": improvement_data,
            "ml_insights": {
                "analysis_engine": analysis_engine,
                "fallback_reason": fallback_reason,
                "predicted_category": ml_prediction.get("predicted_category"),
                "top_predictions": ml_prediction.get("top_predictions", []),
                "classifier_model_version": ml_prediction.get("model_version"),
                "classifier_model_type": ml_prediction.get("model_type"),
                "semantic_similarity_score": ml_match_data.get("semantic_similarity_score", 0.0),
                "skill_coverage_percentage": ml_match_data.get("skill_coverage_percentage", 0.0),
                "combined_match_score": ml_match_data.get("combined_match_score", 0.0),
                "matching_backend": ml_match_data.get("matching_mode"),
                "embedding_model": ml_match_data.get("embedding_model"),
                "embedding_is_pretrained": ml_match_data.get("embedding_is_pretrained", True),
                "related_skills": ml_match_data.get("related_skills", []),
            },
            "security_notes": {
                "prompt_injection_detected": len(injection_findings) > 0,
                "patterns_flagged": len(injection_findings),
                "extraction_method": resume.extraction_method,
                "page_count": resume.page_count,
            },
        }

        # Persist ML result row
        db.query(ResumeAnalysisMLResult).filter(ResumeAnalysisMLResult.analysis_id == analysis.id).delete()
        db.add(
            ResumeAnalysisMLResult(
                analysis_id=analysis.id,
                model_version=str(ml_prediction.get("model_version", "unavailable")),
                predicted_category=str(ml_prediction.get("predicted_category", analysis.target_role)),
                top_predictions_json=ml_prediction.get("top_predictions", []),
                semantic_similarity_score=float(ml_match_data.get("semantic_similarity_score", 0.0)),
                skill_coverage_percentage=float(ml_match_data.get("skill_coverage_percentage", 0.0)),
                combined_match_score=float(ml_match_data.get("combined_match_score", 0.0)),
                matching_backend=str(ml_match_data.get("matching_mode", "tfidf_cosine_fallback")),
                analysis_engine=analysis_engine,
            )
        )

        analysis.overall_score = scoring.overall_score
        analysis.job_match_score = job_match.match_percentage
        analysis.report_json = final_report
        analysis.analysis_status = "completed"
        analysis.current_stage = "completed"
        analysis.stage_message = "Analysis complete. Final report ready."
        analysis.completed_at = datetime.now(timezone.utc)
        db.commit()

    except AIProviderError as exc:
        logger.error("AI provider error during analysis %s: %s", analysis_id, exc)
        db.rollback()
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if analysis:
            analysis.analysis_status = "failed"
            analysis.current_stage = "failed"
            analysis.stage_message = "AI provider error"
            analysis.error_message = str(exc)
            db.commit()
    except Exception as exc:
        logger.exception("Unexpected error during analysis %s: %s", analysis_id, exc)
        db.rollback()
        analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
        if analysis:
            analysis.analysis_status = "failed"
            analysis.current_stage = "failed"
            analysis.stage_message = "Analysis failed"
            analysis.error_message = f"Internal error during analysis: {exc}"
            db.commit()
    finally:
        db.close()
