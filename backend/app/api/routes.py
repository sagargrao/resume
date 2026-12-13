import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_db_connection, get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_secure_storage_name,
    hash_password,
    sanitize_filename,
    verify_password,
)
from app.models.db_models import Analysis, Recommendation, Resume, Skill, User
from app.schemas.analysis import (
    AnalysisHistoryItem,
    AnalysisStartRequest,
    AnalysisStartResponse,
    AnalysisStatusAndReportResponse,
    DashboardStatsResponse,
)
from app.schemas.resume import ResumeDeleteResponse, ResumeUploadResponse
from app.services.ai_provider import check_ai_health, get_ai_config
from app.services.pdf_extractor import PDFExtractionError, extract_text_from_pdf, validate_pdf_bytes
from app.services.pdf_report import generate_analysis_pdf_report
from app.services.resume_agent import ROLE_BENCHMARKS, run_resume_analysis_pipeline
from app.services.resume_improver import generate_improved_resume_pdf
from ml.matching import get_semantic_matcher
from ml.model_registry import load_evaluation_report, load_model_metadata, load_real_world_evaluation_report
from ml.predict import get_classifier_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["ResumeAI API"])
bearer_scheme = HTTPBearer(auto_error=False)


# --- Auth Helpers ---

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AIConfigUpdateRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    ollama_base_url: Optional[str] = None
    ai_base_url: Optional[str] = None


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not credentials:
        return None
    user_id = decode_access_token(credentials.credentials)
    if not user_id:
        return None
    try:
        return db.query(User).filter(User.id == int(user_id)).first()
    except Exception:
        return None


# --- Health & Metadata ---

@router.get("/health")
async def health_check():
    db_ok, db_msg = check_db_connection()
    ai_status = await check_ai_health()
    clf = get_classifier_service()
    matcher = get_semantic_matcher()
    ml_ready = clf.is_ready
    return {
        "status": "ok" if (db_ok and (ai_status.get("available") or ml_ready)) else "degraded",
        "database": {"connected": db_ok, "detail": db_msg},
        "ai_provider": ai_status,
        "ml_model": {
            "classifier_ready": ml_ready,
            "model_version": (clf.metadata or {}).get("model_version") if ml_ready else None,
            "matching_backend": matcher.backend_mode,
        },
        "available_roles": list(ROLE_BENCHMARKS.keys()),
    }


@router.get("/roles")
def list_target_roles():
    return {
        "roles": [
            {"name": role, "core_skills": skills}
            for role, skills in ROLE_BENCHMARKS.items()
        ]
    }


# --- Authentication ---

@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "name": user.name, "email": user.email, "created_at": user.created_at},
    }


@router.post("/auth/login")
def login_user(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user.id, "name": user.name, "email": user.email, "created_at": user.created_at},
    }


@router.get("/auth/me")
def get_current_profile(user: Optional[User] = Depends(get_optional_user)):
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return {"id": user.id, "name": user.name, "email": user.email, "created_at": user.created_at}


# --- AI Model Configuration ---

@router.get("/settings/ai")
def get_ai_settings():
    return get_ai_config().public_summary()


@router.put("/settings/ai")
def update_ai_settings(payload: AIConfigUpdateRequest):
    cfg = get_ai_config()
    cfg.update(
        provider=payload.provider,
        model=payload.model,
        api_key=payload.api_key,
        ollama_base_url=payload.ollama_base_url,
        ai_base_url=payload.ai_base_url,
    )
    return cfg.public_summary()


@router.post("/settings/ai/test")
async def test_ai_settings():
    return await check_ai_health()


# --- Resume Upload & Deletion ---

@router.post("/resumes/upload", response_model=ResumeUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    settings = get_settings()
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Invalid file format. Only PDF files (.pdf) are accepted.")

    content = await file.read()
    try:
        validate_pdf_bytes(content, settings.MAX_UPLOAD_SIZE_MB)
    except PDFExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    sanitized_name = sanitize_filename(file.filename)
    storage_name = generate_secure_storage_name(sanitized_name)
    storage_path = settings.upload_path / storage_name

    try:
        storage_path.write_bytes(content)
        extracted = extract_text_from_pdf(storage_path, enable_ocr=settings.ENABLE_OCR)
    except PDFExtractionError as exc:
        if storage_path.exists():
            storage_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        if storage_path.exists():
            storage_path.unlink(missing_ok=True)
        logger.exception("Failed to process uploaded PDF")
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {exc}")

    resume = Resume(
        user_id=current_user.id if current_user else None,
        original_filename=sanitized_name,
        file_path=str(storage_path),
        file_size_bytes=len(content),
        page_count=extracted.page_count,
        extraction_method=extracted.extraction_method,
        extracted_text=extracted.text,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    preview = extracted.text[:350].replace("\n", " ").strip()
    return ResumeUploadResponse(
        resume_id=resume.id,
        original_filename=resume.original_filename,
        file_size_bytes=resume.file_size_bytes,
        page_count=resume.page_count,
        extraction_method=resume.extraction_method,
        character_count=extracted.character_count,
        text_preview=preview,
        uploaded_at=resume.uploaded_at,
    )


@router.delete("/resumes/{resume_id}", response_model=ResumeDeleteResponse)
def delete_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.query(Resume).filter(Resume.id == resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")

    file_path = Path(resume.file_path)
    if file_path.exists() and file_path.is_file():
        file_path.unlink(missing_ok=True)

    # Clean up any generated improved resume PDFs for this resume's analyses
    for an in resume.analyses:
        if isinstance(an.report_json, dict):
            imp_path_str = (an.report_json.get("resume_improvement") or {}).get("improved_pdf_path")
            if imp_path_str:
                imp_p = Path(imp_path_str)
                if imp_p.exists() and imp_p.is_file():
                    imp_p.unlink(missing_ok=True)

    db.delete(resume)
    db.commit()
    return ResumeDeleteResponse(
        deleted=True,
        resume_id=resume_id,
        message="Resume file and all associated analyses were permanently deleted.",
    )


# --- Autonomous Analysis Execution & Retrieval ---

@router.post("/analysis/start", response_model=AnalysisStartResponse, status_code=status.HTTP_202_ACCEPTED)
async def start_analysis(
    payload: AnalysisStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(Resume.id == payload.resume_id).first()
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found. Please upload a PDF first.")

    settings = get_settings()
    use_llm = settings.ENABLE_LLM_ENHANCEMENT if payload.use_llm is None else bool(payload.use_llm)

    # Fast local ML mode does NOT require external LLM health check HTTP round-trip
    clf = get_classifier_service()
    if use_llm:
        ai_health = await check_ai_health()
        if not ai_health.get("available") and not clf.is_ready:
            raise HTTPException(
                status_code=503,
                detail=f"Both AI Provider ({ai_health.get('detail', 'unavailable')}) and local ML model ({clf.load_error or 'not loaded'}) are unavailable.",
            )
    elif not clf.is_ready:
        # Check if an external AI provider is available as fallback when ML model is missing
        ai_health = await check_ai_health()
        if not ai_health.get("available"):
            raise HTTPException(
                status_code=503,
                detail=f"Both AI Provider ({ai_health.get('detail', 'unavailable')}) and local ML model ({clf.load_error or 'not loaded'}) are unavailable.",
            )

    analysis = Analysis(
        resume_id=resume.id,
        target_role=payload.target_role.strip(),
        job_description=payload.job_description.strip() if payload.job_description else None,
        analysis_status="processing",
        current_stage="reading_resume",
        stage_message="Running ultra-fast local ML analysis..." if not use_llm else "Running hybrid ML + AI analysis...",
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    background_tasks.add_task(run_resume_analysis_pipeline, analysis.id, use_llm)

    return AnalysisStartResponse(
        analysis_id=analysis.id,
        status=analysis.analysis_status,
        current_stage=analysis.current_stage,
        message="AI Resume Analyzer Agent started.",
    )


@router.get("/analysis/history", response_model=List[AnalysisHistoryItem])
def get_analysis_history(
    saved_only: bool = False,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    query = db.query(Analysis, Resume).join(Resume, Analysis.resume_id == Resume.id)
    if saved_only:
        query = query.filter(Analysis.is_saved.is_(True))
    rows = query.order_by(desc(Analysis.created_at)).limit(min(limit, 200)).all()

    items: List[AnalysisHistoryItem] = []
    for analysis, resume in rows:
        candidate_name = None
        if isinstance(analysis.report_json, dict):
            candidate_name = analysis.report_json.get("candidate_overview", {}).get("full_name")
        items.append(
            AnalysisHistoryItem(
                id=analysis.id,
                resume_id=analysis.resume_id,
                original_filename=resume.original_filename,
                candidate_name=candidate_name,
                target_role=analysis.target_role,
                overall_score=analysis.overall_score,
                job_match_score=analysis.job_match_score,
                analysis_status=analysis.analysis_status,
                current_stage=analysis.current_stage,
                is_saved=bool(analysis.is_saved),
                created_at=analysis.created_at,
                completed_at=analysis.completed_at,
            )
        )
    return items


@router.get("/analysis/{analysis_id}", response_model=AnalysisStatusAndReportResponse)
def get_analysis_detail(analysis_id: int, db: Session = Depends(get_db)):
    row = (
        db.query(Analysis, Resume)
        .join(Resume, Analysis.resume_id == Resume.id)
        .filter(Analysis.id == analysis_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    analysis, resume = row
    return AnalysisStatusAndReportResponse(
        id=analysis.id,
        resume_id=analysis.resume_id,
        original_filename=resume.original_filename,
        target_role=analysis.target_role,
        job_description=analysis.job_description,
        analysis_status=analysis.analysis_status,
        current_stage=analysis.current_stage,
        stage_message=analysis.stage_message,
        error_message=analysis.error_message,
        overall_score=analysis.overall_score,
        job_match_score=analysis.job_match_score,
        is_saved=bool(analysis.is_saved),
        created_at=analysis.created_at,
        completed_at=analysis.completed_at,
        report=analysis.report_json,
    )


@router.patch("/analysis/{analysis_id}/save")
def toggle_save_analysis(analysis_id: int, db: Session = Depends(get_db)):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    analysis.is_saved = not bool(analysis.is_saved)
    db.commit()
    return {"id": analysis.id, "is_saved": analysis.is_saved}


@router.delete("/analysis/{analysis_id}")
def delete_analysis(analysis_id: int, db: Session = Depends(get_db)):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    db.delete(analysis)
    db.commit()
    return {"deleted": True, "analysis_id": analysis_id}


@router.get("/analysis/{analysis_id}/report")
def download_analysis_pdf_report(analysis_id: int, db: Session = Depends(get_db)):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if analysis.analysis_status != "completed" or not analysis.report_json:
        raise HTTPException(status_code=400, detail="Analysis report is not ready yet.")

    pdf_bytes = generate_analysis_pdf_report(
        analysis_id=analysis.id,
        target_role=analysis.target_role,
        overall_score=analysis.overall_score or 0.0,
        job_match_score=analysis.job_match_score or 0.0,
        report=analysis.report_json,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="ResumeAI_Report_{analysis_id}.pdf"'
        },
    )


@router.get("/analysis/{analysis_id}/improved-resume")
def download_improved_resume_pdf(analysis_id: int, db: Session = Depends(get_db)):
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if analysis.analysis_status != "completed" or not analysis.report_json:
        raise HTTPException(status_code=400, detail="Analysis is not completed yet.")

    imp = analysis.report_json.get("resume_improvement") or {}
    imp_path_str = imp.get("improved_pdf_path")
    if not imp_path_str:
        raise HTTPException(status_code=404, detail="Improved resume PDF is not available for this analysis.")

    imp_path = Path(imp_path_str)
    if not imp_path.exists():
        # On-demand generation if deferred background task hasn't written it yet
        resume = db.query(Resume).filter(Resume.id == analysis.resume_id).first()
        if not resume or not Path(resume.file_path).exists():
            raise HTTPException(status_code=404, detail="Original resume PDF missing; cannot generate improved PDF.")
        generate_improved_resume_pdf(
            original_pdf_path=Path(resume.file_path),
            improved_text=imp.get("improved_text", resume.extracted_text),
            rewrites=imp.get("rewrites", []),
            output_pdf_path=imp_path,
        )

    pdf_bytes = imp_path.read_bytes()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="Improved_Resume_{analysis_id}.pdf"'
        },
    )


# --- Dashboard Analytics ---

@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(db: Session = Depends(get_db)):
    completed_query = db.query(Analysis).filter(Analysis.analysis_status == "completed")
    total_completed = completed_query.count()
    avg_score = db.query(func.avg(Analysis.overall_score)).filter(Analysis.analysis_status == "completed").scalar() or 0.0
    avg_match = db.query(func.avg(Analysis.job_match_score)).filter(Analysis.analysis_status == "completed").scalar() or 0.0
    saved_count = db.query(Analysis).filter(Analysis.is_saved.is_(True)).count()

    # Role distribution
    role_rows = (
        db.query(Analysis.target_role, func.count(Analysis.id))
        .filter(Analysis.analysis_status == "completed")
        .group_by(Analysis.target_role)
        .all()
    )
    role_distribution = [{"role": r, "count": int(c)} for r, c in role_rows]

    # Top detected skills
    top_skill_rows = (
        db.query(Skill.skill_name, func.count(Skill.id).label("cnt"))
        .filter(Skill.skill_status.in_(["explicit", "inferred"]))
        .group_by(Skill.skill_name)
        .order_by(desc("cnt"))
        .limit(10)
        .all()
    )
    top_skills = [{"skill": name, "count": int(cnt)} for name, cnt in top_skill_rows]

    # Top missing skills
    missing_rows = (
        db.query(Skill.skill_name, func.count(Skill.id).label("cnt"))
        .filter(Skill.skill_status == "missing")
        .group_by(Skill.skill_name)
        .order_by(desc("cnt"))
        .limit(8)
        .all()
    )
    missing_skills_top = [{"skill": name, "count": int(cnt)} for name, cnt in missing_rows]

    recent = get_analysis_history(saved_only=False, limit=6, db=db)

    return DashboardStatsResponse(
        total_resumes_analyzed=total_completed,
        average_resume_score=round(float(avg_score), 1),
        average_job_match_score=round(float(avg_match), 1),
        saved_reports_count=saved_count,
        recent_analyses=recent,
        role_distribution=role_distribution,
        top_skills=top_skills,
        missing_skills_top=missing_skills_top,
    )


# --- Custom ML Model Endpoints ---

class ModelPredictRequest(BaseModel):
    resume_text: str = Field(min_length=15, max_length=50000)
    top_k: int = Field(default=3, ge=1, le=10)


class ModelMatchRequest(BaseModel):
    resume_text: str = Field(min_length=15, max_length=50000)
    job_description: str = Field(default="", max_length=20000)
    target_role: str = Field(default="Software Engineer", max_length=120)


@router.get("/model/status")
def get_model_status():
    clf = get_classifier_service()
    matcher = get_semantic_matcher()
    meta = load_model_metadata()
    return {
        "classifier_ready": clf.is_ready,
        "classifier_error": clf.load_error,
        "metadata": meta,
        "semantic_matcher": {
            "backend_mode": matcher.backend_mode,
            "embedding_model": matcher.model_name if matcher.is_loaded else "tfidf_cosine_fallback",
            "is_pretrained": True,
        },
    }


@router.get("/model/metrics")
def get_model_metrics():
    report = load_evaluation_report()
    if not report:
        raise HTTPException(status_code=404, detail="Model evaluation report not found. Run 'python -m ml.train' first.")
    real_world = load_real_world_evaluation_report()
    return {
        **report,
        "synthetic_evaluation": report,
        "real_world_evaluation": real_world,
    }


@router.post("/model/predict")
def predict_resume_category(payload: ModelPredictRequest):
    clf = get_classifier_service()
    if not clf.is_ready:
        raise HTTPException(status_code=503, detail=clf.load_error or "Trained ML model is not loaded.")
    try:
        return clf.predict(payload.resume_text, top_k=payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/model/match")
def match_resume_and_jd(payload: ModelMatchRequest):
    matcher = get_semantic_matcher()
    benchmark = ROLE_BENCHMARKS.get(payload.target_role, ROLE_BENCHMARKS["Software Engineer"])
    res = matcher.match_resume_to_jd(
        payload.resume_text,
        payload.job_description,
        role_skills_fallback=benchmark,
    )
    return {
        "target_role": payload.target_role,
        **res,
    }
