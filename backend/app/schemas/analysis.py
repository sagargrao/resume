from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


# --- Stage 2: Structured Information Extraction ---

class EducationEntry(BaseModel):
    degree: Optional[str] = None
    field_of_study: Optional[str] = None
    institution: Optional[str] = None
    year_or_duration: Optional[str] = None
    grade_or_cgpa: Optional[str] = None


class ProjectEntry(BaseModel):
    title: str
    description: Optional[str] = None
    technologies: List[str] = Field(default_factory=list)
    outcomes_or_metrics: Optional[str] = None


class ExperienceEntry(BaseModel):
    role: Optional[str] = None
    organization: Optional[str] = None
    duration: Optional[str] = None
    responsibilities: List[str] = Field(default_factory=list)
    experience_type: Literal["internship", "work"] = "work"


class ExtractedResumeInfo(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    career_objective_or_summary: Optional[str] = None
    education: List[EducationEntry] = Field(default_factory=list)
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    projects: List[ProjectEntry] = Field(default_factory=list)
    internships: List[ExperienceEntry] = Field(default_factory=list)
    work_experience: List[ExperienceEntry] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)


# --- Stage 3: Categorized Skill Analysis ---

class CategorizedSkill(BaseModel):
    skill_name: str
    category: Literal[
        "Programming Languages",
        "Frontend Technologies",
        "Backend Technologies",
        "Databases",
        "Frameworks",
        "Cloud Technologies",
        "Development Tools",
        "Soft Skills",
    ]
    source_type: Literal["explicit", "inferred"] = "explicit"
    evidence: Optional[str] = None


class SkillAnalysisResult(BaseModel):
    skills: List[CategorizedSkill] = Field(default_factory=list)
    summary: Optional[str] = None


# --- Stage 4: Resume Quality Analysis ---

class QualityCriterion(BaseModel):
    criterion: str
    score_out_of_10: float = Field(ge=0, le=10)
    status: Literal["strong", "moderate", "needs_improvement"]
    feedback: str


class ResumeQualityResult(BaseModel):
    ats_compatibility_score: float = Field(ge=0, le=100)
    ats_assessment: str
    criteria: List[QualityCriterion] = Field(default_factory=list)
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)


# --- Stage 5: Job Description Matching ---

class JobMatchResult(BaseModel):
    has_job_description: bool
    target_role: str
    match_percentage: float = Field(ge=0, le=100)
    matching_skills: List[str] = Field(default_factory=list)
    missing_required_skills: List[str] = Field(default_factory=list)
    partially_matching_skills: List[str] = Field(default_factory=list)
    relevant_experience_assessment: str
    education_requirement_assessment: str
    keyword_coverage_percentage: float = Field(ge=0, le=100)
    explanation: str


# --- Stage 6: Scoring Engine ---

class SectionScore(BaseModel):
    section: str
    score: float
    max_score: float
    explanation: str


class ScoringResult(BaseModel):
    overall_score: float = Field(ge=0, le=100)
    scoring_mode: Literal["job_targeted", "general_fresher"]
    section_scores: List[SectionScore] = Field(default_factory=list)
    disclaimer: str = (
        "This score is an educational AI-assisted evaluation based on transparent rubric criteria "
        "and is not an official employer ATS result or guarantee of job selection."
    )


# --- Stage 7: Recommendation Engine ---

class RecommendationItem(BaseModel):
    category: Literal[
        "Skills to Learn",
        "Missing Keywords",
        "Project Improvements",
        "Summary Improvements",
        "Achievement Improvements",
        "Recommended Certifications",
        "Project Ideas",
    ]
    priority: Literal["high", "medium", "low"]
    recommendation: str
    rationale: Optional[str] = None


class RecommendationResult(BaseModel):
    recommendations: List[RecommendationItem] = Field(default_factory=list)
    learning_roadmap: List[str] = Field(default_factory=list)


# --- API Request / Response Models ---

class AnalysisStartRequest(BaseModel):
    resume_id: int
    target_role: str = Field(default="Software Engineer", min_length=2, max_length=120)
    job_description: Optional[str] = Field(default=None, max_length=15000)
    use_llm: Optional[bool] = Field(default=None)


class AnalysisStartResponse(BaseModel):
    analysis_id: int
    status: str
    current_stage: str
    message: str


class AnalysisStatusAndReportResponse(BaseModel):
    id: int
    resume_id: int
    original_filename: str
    target_role: str
    job_description: Optional[str] = None
    analysis_status: str
    current_stage: str
    stage_message: Optional[str] = None
    error_message: Optional[str] = None
    overall_score: Optional[float] = None
    job_match_score: Optional[float] = None
    is_saved: bool = False
    created_at: datetime
    completed_at: Optional[datetime] = None
    report: Optional[Dict[str, Any]] = None


class AnalysisHistoryItem(BaseModel):
    id: int
    resume_id: int
    original_filename: str
    candidate_name: Optional[str] = None
    target_role: str
    overall_score: Optional[float] = None
    job_match_score: Optional[float] = None
    analysis_status: str
    current_stage: str
    is_saved: bool
    created_at: datetime
    completed_at: Optional[datetime] = None


class DashboardStatsResponse(BaseModel):
    total_resumes_analyzed: int
    average_resume_score: float
    average_job_match_score: float
    saved_reports_count: int
    recent_analyses: List[AnalysisHistoryItem] = Field(default_factory=list)
    role_distribution: List[Dict[str, Any]] = Field(default_factory=list)
    top_skills: List[Dict[str, Any]] = Field(default_factory=list)
    missing_skills_top: List[Dict[str, Any]] = Field(default_factory=list)
