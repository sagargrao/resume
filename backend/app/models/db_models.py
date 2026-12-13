from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow():
    return datetime.now(timezone.utc)


# Use LONGTEXT on MySQL for large resumes and TEXT on SQLite (tests)
LargeText = Text().with_variant(LONGTEXT, "mysql")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    page_count = Column(Integer, nullable=False, default=0)
    extraction_method = Column(String(40), nullable=False, default="pymupdf")
    extracted_text = Column(LargeText, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    user = relationship("User", back_populates="resumes")
    analyses = relationship("Analysis", back_populates="resume", cascade="all, delete-orphan")


class Analysis(Base):
    __tablename__ = "analyses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False, index=True)
    target_role = Column(String(120), nullable=False, index=True)
    job_description = Column(LargeText, nullable=True)
    overall_score = Column(Float, nullable=True)
    job_match_score = Column(Float, nullable=True)
    analysis_status = Column(String(32), nullable=False, default="pending", index=True)
    current_stage = Column(String(64), nullable=False, default="queued")
    stage_message = Column(String(255), nullable=True)
    error_message = Column(Text, nullable=True)
    is_saved = Column(Boolean, nullable=False, default=False, index=True)
    report_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    resume = relationship("Resume", back_populates="analyses")
    skills = relationship("Skill", back_populates="analysis", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="analysis", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_analyses_status_created", "analysis_status", "created_at"),
    )


class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    skill_name = Column(String(120), nullable=False, index=True)
    skill_category = Column(String(80), nullable=False, index=True)
    skill_status = Column(String(40), nullable=False, index=True)

    analysis = relationship("Analysis", back_populates="skills")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    recommendation = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False, default="medium", index=True)
    category = Column(String(80), nullable=False, index=True)

    analysis = relationship("Analysis", back_populates="recommendations")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version = Column(String(64), nullable=False, unique=True, index=True)
    model_name = Column(String(120), nullable=False)
    vectorizer_info = Column(String(255), nullable=False)
    embedding_model = Column(String(160), nullable=False)
    dataset_source = Column(String(160), nullable=False)
    is_synthetic_demo = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ModelTrainingRun(Base):
    __tablename__ = "model_training_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    train_samples = Column(Integer, nullable=False)
    val_samples = Column(Integer, nullable=False)
    test_samples = Column(Integer, nullable=False)
    num_classes = Column(Integer, nullable=False)
    random_state = Column(Integer, nullable=False, default=42)
    best_val_f1 = Column(Float, nullable=True)
    trained_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ModelEvaluationMetric(Base):
    __tablename__ = "model_evaluation_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    accuracy = Column(Float, nullable=False)
    precision_macro = Column(Float, nullable=False)
    recall_macro = Column(Float, nullable=False)
    f1_macro = Column(Float, nullable=False)
    matching_precision_at_1 = Column(Float, nullable=True)
    confusion_matrix_json = Column(JSON, nullable=True)
    per_class_report_json = Column(JSON, nullable=True)
    evaluated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ResumeAnalysisMLResult(Base):
    __tablename__ = "resume_analysis_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analysis_id = Column(Integer, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True)
    model_version = Column(String(64), nullable=False)
    predicted_category = Column(String(120), nullable=False, index=True)
    top_predictions_json = Column(JSON, nullable=True)
    semantic_similarity_score = Column(Float, nullable=False, default=0.0)
    skill_coverage_percentage = Column(Float, nullable=False, default=0.0)
    combined_match_score = Column(Float, nullable=False, default=0.0)
    matching_backend = Column(String(80), nullable=False)
    analysis_engine = Column(String(80), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
