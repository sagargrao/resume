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
