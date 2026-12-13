import asyncio
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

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
    has_jd = job_match.has_job_description

    explicit_tech = [s for s in skill_analysis.skills if s.category != "Soft Skills" and s.source_type == "explicit"]
    inferred_tech = [s for s in skill_analysis.skills if s.category != "Soft Skills" and s.source_type == "inferred"]
    soft_skills = [s for s in skill_analysis.skills if s.category == "Soft Skills"]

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

    edu_count = len(extracted.education)
    edu_quality = next((c.score_out_of_10 for c in quality.criteria if "education" in c.criterion.lower()), 5.0)
    if edu_count == 0:
        edu_score = 3.0
        edu_exp = "No formal education entries were detected in the resume."
    else:
        edu_score = round(min(15.0, 6.0 + (edu_quality / 10.0) * 9.0), 1)
        edu_exp = f"Found {edu_count} education entry/entries; presentation rated {edu_quality:.1f}/10."

    max_struct = 15.0 if has_jd else 20.0
    struct_score = round((quality.ats_compatibility_score / 100.0) * max_struct, 1)
    struct_exp = f"ATS compatibility and readability assessed at {quality.ats_compatibility_score:.0f}/100."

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


def _run_ml_classify(classifier, safe_text: str, fallback_role: str) -> tuple[Dict[str, Any], float]:
    t0 = time.perf_counter()
    result: Dict[str, Any] = {
        "predicted_category": fallback_role,
        "top_predictions": [],
        "model_version": "unavailable",
        "model_type": "unavailable",
    }
    if classifier.is_ready:
        try:
            result = classifier.predict(safe_text)
        except Exception as exc:
            logger.warning("ML classifier inference warning: %s", exc)
    return result, round((time.perf_counter() - t0) * 1000.0, 2)


def _run_semantic_match(matcher, safe_text: str, jd_text: str, benchmark_skills: List[str]) -> tuple[Dict[str, Any], float]:
    t0 = time.perf_counter()
    res = matcher.match_resume_to_jd(safe_text, jd_text, role_skills_fallback=benchmark_skills)
    return res, round((time.perf_counter() - t0) * 1000.0, 2)


def _run_deterministic_extract(safe_text: str) -> tuple[ExtractedResumeInfo, float]:
    t0 = time.perf_counter()
    ext = deterministic_extract_info(safe_text)
    return ext, round((time.perf_counter() - t0) * 1000.0, 2)


async def run_resume_analysis_pipeline(analysis_id: int, use_llm: Optional[bool] = None) -> None:
    """
    Ultra-fast autonomous resume analysis pipeline:
    - Primary engine: Local ML (TF-IDF + LogisticRegression, pretrained all-MiniLM-L6-v2, pre-compiled skill taxonomy)
      running off the event loop in parallel via asyncio.to_thread.
    - Optional LLM enhancement (Ollama/Gemini) when use_llm=True or ENABLE_LLM_ENHANCEMENT=true.
    - Single consolidated DB transaction at completion + deferred PDF file generation.
    """
    t_pipeline_start = time.perf_counter()
    settings = get_settings()
    enable_llm = settings.ENABLE_LLM_ENHANCEMENT if use_llm is None else bool(use_llm)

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

        # 1. Text preprocessing & injection neutralization
        t_prep0 = time.perf_counter()
        safe_resume_text, injection_findings = _prepare_resume_text(resume.extracted_text)
        jd_text = (analysis.job_description or "").strip()
        has_jd = len(jd_text) >= 20
        benchmark_skills = ROLE_BENCHMARKS.get(analysis.target_role, ROLE_BENCHMARKS["Software Engineer"])
        preprocessing_ms = round((time.perf_counter() - t_prep0) * 1000.0, 2)

        # 2. Parallel local ML tasks offloaded to thread pool (never blocking event loop)
        classifier = get_classifier_service()
        matcher = get_semantic_matcher()

        (ml_prediction, classification_ms), (ml_match_data, matching_ms), (det_extracted, extract_ms) = await asyncio.gather(
            asyncio.to_thread(_run_ml_classify, classifier, safe_resume_text, analysis.target_role),
            asyncio.to_thread(_run_semantic_match, matcher, safe_resume_text, jd_text, benchmark_skills),
            asyncio.to_thread(_run_deterministic_extract, safe_resume_text),
        )

        # 3. Primary Fast Local ML vs Optional LLM Enhancement
        llm_processing_ms = 0.0
        analysis_engine = "fast_local_ml"
        fallback_reason: Optional[str] = None

        if enable_llm:
            t_llm0 = time.perf_counter()
            analysis_engine = "hybrid_ml_plus_llm"
            try:
                _update_stage(db, analysis, "extracting_info", "Enhancing extraction & recommendations with configured LLM...")
                extracted = await generate_structured_json(
                    system_prompt=(
                        "You are a precise Resume Information Extraction Agent. "
                        "Extract ONLY facts explicitly present in the resume. "
                        "Return null for missing scalar fields and [] for missing lists."
                    ),
                    user_prompt=f"<resume_data>\n{safe_resume_text}\n</resume_data>",
                    schema_model=ExtractedResumeInfo,
                )
                skill_analysis = deterministic_skill_analysis(ml_match_data)
                quality = deterministic_quality_analysis(extracted, skill_analysis, safe_resume_text)
                job_match = deterministic_job_match(analysis.target_role, has_jd, ml_match_data, extracted)
                scoring = _compute_transparent_scores(extracted, skill_analysis, quality, job_match)
                recommendations = await generate_structured_json(
                    system_prompt=(
                        "You are a Career Coach Agent. Generate concise, actionable recommendations grounded strictly "
                        "in the candidate's actual resume and target role. Never fabricate experience."
                    ),
                    user_prompt=(
                        f"Target Role: {analysis.target_role}\nOverall Score: {scoring.overall_score}/100\n"
                        f"Missing Skills: {job_match.missing_required_skills}\nWeaknesses: {quality.weaknesses}"
                    ),
                    schema_model=RecommendationResult,
                )
            except AIProviderError as llm_exc:
                analysis_engine = "ml_fallback_engine"
                fallback_reason = str(llm_exc)
                logger.warning("Optional LLM unavailable (%s). Using fast local ML results.", llm_exc)
                extracted = det_extracted
                skill_analysis = deterministic_skill_analysis(ml_match_data)
                quality = deterministic_quality_analysis(extracted, skill_analysis, safe_resume_text)
                job_match = deterministic_job_match(analysis.target_role, has_jd, ml_match_data, extracted)
                scoring = _compute_transparent_scores(extracted, skill_analysis, quality, job_match)
                recommendations = deterministic_recommendations(analysis.target_role, job_match, quality)
            llm_processing_ms = round((time.perf_counter() - t_llm0) * 1000.0, 2)
        else:
            t_score0 = time.perf_counter()
            extracted = det_extracted
            skill_analysis = deterministic_skill_analysis(ml_match_data)
            quality = deterministic_quality_analysis(extracted, skill_analysis, safe_resume_text)
            job_match = deterministic_job_match(analysis.target_role, has_jd, ml_match_data, extracted)
            scoring = _compute_transparent_scores(extracted, skill_analysis, quality, job_match)
            recommendations = deterministic_recommendations(analysis.target_role, job_match, quality)
            scoring_ms = round((time.perf_counter() - t_score0) * 1000.0, 2)

        if enable_llm:
            t_score0 = time.perf_counter()
            scoring_ms = round((time.perf_counter() - t_score0) * 1000.0, 2)

        # 4. Fast Resume Improvement (in-memory; PDF file generation is deferred so results show immediately!)
        t_imp0 = time.perf_counter()
        improvement_data = await generate_resume_improvements(
            resume_text=resume.extracted_text,
            target_role=analysis.target_role,
            job_description=analysis.job_description,
            original_score=scoring.overall_score,
            job_match_data=job_match.model_dump(),
            use_llm=enable_llm,
            precomputed_ml_match=ml_match_data,
        )
        improved_pdf_filename = f"improved_{analysis.id}_{resume.original_filename}"
        improved_pdf_path = settings.upload_path / improved_pdf_filename
        improvement_data["improved_pdf_path"] = str(improved_pdf_path)
        improvement_ms = round((time.perf_counter() - t_imp0) * 1000.0, 2)

        # 5. Single consolidated DB write
        t_db0 = time.perf_counter()
        db.query(Skill).filter(Skill.analysis_id == analysis.id).delete()
        db.query(Recommendation).filter(Recommendation.analysis_id == analysis.id).delete()
        db.query(ResumeAnalysisMLResult).filter(ResumeAnalysisMLResult.analysis_id == analysis.id).delete()

        seen_skills = set()
        for sk in skill_analysis.skills:
            key = (sk.skill_name.lower(), sk.source_type)
            if key not in seen_skills:
                seen_skills.add(key)
                db.add(Skill(analysis_id=analysis.id, skill_name=sk.skill_name[:120], skill_category=sk.category[:80], skill_status=sk.source_type))

        for m_skill in job_match.missing_required_skills:
            db.add(Skill(analysis_id=analysis.id, skill_name=m_skill[:120], skill_category="Missing Required", skill_status="missing"))

        for rec in recommendations.recommendations:
            db.add(Recommendation(analysis_id=analysis.id, recommendation=rec.recommendation, priority=rec.priority, category=rec.category))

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

        db_saving_ms = round((time.perf_counter() - t_db0) * 1000.0, 2)
        total_analysis_ms = round((time.perf_counter() - t_pipeline_start) * 1000.0, 2)

        timings_ms = {
            "preprocessing_ms": preprocessing_ms,
            "classification_ms": classification_ms,
            "skill_extraction_and_matching_ms": matching_ms,
            "deterministic_extraction_ms": extract_ms,
            "scoring_ms": scoring_ms,
            "llm_processing_ms": llm_processing_ms,
            "improvement_ms": improvement_ms,
            "db_saving_ms": db_saving_ms,
            "total_analysis_ms": total_analysis_ms,
        }

        final_report = {
            "candidate_overview": extracted.model_dump(),
            "skill_analysis": skill_analysis.model_dump(),
            "quality_analysis": quality.model_dump(),
            "job_match": job_match.model_dump(),
            "scoring": scoring.model_dump(),
            "recommendations": recommendations.model_dump(),
            "resume_improvement": improvement_data,
            "performance": timings_ms,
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

        analysis.overall_score = scoring.overall_score
        analysis.job_match_score = job_match.match_percentage
        analysis.report_json = final_report
        analysis.analysis_status = "completed"
        analysis.current_stage = "completed"
        analysis.stage_message = f"Analysis complete in {total_analysis_ms / 1000.0:.2f}s."
        analysis.completed_at = datetime.now(timezone.utc)
        db.commit()

        logger.info(
            "Analysis #%s completed in %.2fms (engine=%s, classify=%.1fms, match=%.1fms, db=%.1fms)",
            analysis.id,
            total_analysis_ms,
            analysis_engine,
            classification_ms,
            matching_ms,
            db_saving_ms,
        )

        # Deferred improved-PDF generation after analysis is already marked completed
        orig_pdf_path = Path(resume.file_path)
        if orig_pdf_path.exists() and not improved_pdf_path.exists():
            try:
                pdf_meta = await asyncio.to_thread(
                    generate_improved_resume_pdf,
                    orig_pdf_path,
                    improvement_data["improved_text"],
                    improvement_data["rewrites"],
                    improved_pdf_path,
                )
                improvement_data.update(pdf_meta)
                final_report["resume_improvement"] = improvement_data
                analysis.report_json = final_report
                db.commit()
            except Exception as pdf_exc:
                logger.warning("Deferred improved PDF generation failed for analysis %s: %s", analysis.id, pdf_exc)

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
