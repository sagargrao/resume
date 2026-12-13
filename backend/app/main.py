import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from fastapi.staticfiles import StaticFiles

# Ensure project root (ai-resume-analyzer/) is importable for `ml.*`
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.api.routes import router as api_router
from app.core.config import get_settings
from app.core.database import check_db_connection, get_session_local, init_db
from app.services.ai_provider import check_ai_health
from app.models.db_models import ModelEvaluationMetric, ModelTrainingRun, ModelVersion
from ml.matching import get_semantic_matcher
from ml.model_registry import load_evaluation_report, load_model_metadata
from ml.predict import get_classifier_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


def _sync_ml_metadata_to_db() -> None:
    """Persist trained model metadata & evaluation metrics into MySQL if available."""
    meta = load_model_metadata()
    if not meta:
        return
    eval_rep = load_evaluation_report()
    matcher = get_semantic_matcher()
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        version_str = meta.get("model_version", "v1.0.0")
        mv = db.query(ModelVersion).filter(ModelVersion.version == version_str).first()
        if not mv:
            mv = ModelVersion(
                version=version_str,
                model_name=meta.get("model_name", "LogisticRegression"),
                vectorizer_info=meta.get("vectorizer", "TfidfVectorizer"),
                embedding_model=matcher.model_name if matcher.is_loaded else "tfidf_cosine_fallback",
                dataset_source=meta.get("dataset_source", "unknown"),
                is_synthetic_demo=bool(meta.get("is_synthetic_demo", True)),
                is_active=True,
            )
            db.add(mv)
            db.commit()
            db.refresh(mv)

            db.add(
                ModelTrainingRun(
                    model_version_id=mv.id,
                    train_samples=int(meta.get("train_samples", 0)),
                    val_samples=int(meta.get("val_samples", 0)),
                    test_samples=int(meta.get("test_samples", 0)),
                    num_classes=int(meta.get("num_classes", 0)),
                    random_state=int(meta.get("random_state", 42)),
                    best_val_f1=meta.get("best_validation_f1_macro"),
                )
            )
            if eval_rep:
                db.add(
                    ModelEvaluationMetric(
                        model_version_id=mv.id,
                        accuracy=float(eval_rep.get("accuracy", 0.0)),
                        precision_macro=float(eval_rep.get("precision_macro", 0.0)),
                        recall_macro=float(eval_rep.get("recall_macro", 0.0)),
                        f1_macro=float(eval_rep.get("f1_macro", 0.0)),
                        matching_precision_at_1=(eval_rep.get("semantic_matching_evaluation") or {}).get("precision_at_1"),
                        confusion_matrix_json=eval_rep.get("confusion_matrix"),
                        per_class_report_json=eval_rep.get("per_class_report"),
                    )
                )
            db.commit()
    except Exception as exc:
        logger.warning("Could not sync ML metadata to MySQL: %s", exc)
        db.rollback()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load custom trained ML classifier and semantic matcher once at startup
    classifier = get_classifier_service()
    classifier.load()
    matcher = get_semantic_matcher()
    matcher.load()

    ok, msg = check_db_connection()
    if ok:
        try:
            init_db()
            _sync_ml_metadata_to_db()
            logger.info("Database connected, schema verified, and ML metadata synced.")
        except Exception as exc:
            logger.error("Failed to initialize database tables: %s", exc)
    else:
        logger.warning("Database not reachable on startup: %s", msg)

    ai_status = await check_ai_health()
    if ai_status.get("available"):
        logger.info("AI provider ready: %s (%s)", ai_status.get("provider"), ai_status.get("model"))
    else:
        logger.warning(
            "AI provider unavailable on startup (%s/%s): %s",
            ai_status.get("provider"),
            ai_status.get("model"),
            ai_status.get("detail"),
        )
    yield


settings = get_settings()
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Autonomous Task-Specific AI Resume Analyzer Agent with Custom ML, Pretrained Embeddings & MySQL",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.error("Database error on %s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database connection or query error. Please verify MySQL is running and credentials in .env are valid."
        },
    )


app.include_router(api_router)


# Serve the production frontend from the same service when it has been built.
FRONTEND_DIR = PROJECT_ROOT / "backend" / "dist"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
        "model_status": "/api/model/status",
    }
