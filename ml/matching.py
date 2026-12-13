import logging
import re
from typing import Any, Dict, List, Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ml.preprocess import clean_resume_text

logger = logging.getLogger(__name__)

SKILL_TAXONOMY: Dict[str, List[str]] = {
    "Programming Languages": [
        "Python", "Java", "C++", "C#", "JavaScript", "TypeScript", "R", "Go", "Rust", "SQL", "Bash", "PHP", "Kotlin", "Swift",
    ],
    "Frontend Technologies": [
        "React", "Next.js", "Angular", "Vue", "HTML5", "HTML", "CSS3", "CSS", "Tailwind CSS", "Redux", "Vite", "Figma", "Responsive Design",
    ],
    "Backend Technologies": [
        "FastAPI", "Django", "Flask", "Spring Boot", "Spring MVC", "Node.js", "Express", "REST APIs", "GraphQL", "Microservices", "JWT", "Hibernate", "JPA",
    ],
    "Databases": [
        "MySQL", "PostgreSQL", "MongoDB", "Redis", "SQLite", "SQLAlchemy", "Oracle",
    ],
    "Cloud & DevOps": [
        "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Terraform", "CI/CD", "GitHub Actions", "Jenkins", "Linux", "Prometheus", "Grafana", "Ansible",
    ],
    "Data & ML": [
        "Pandas", "NumPy", "Scikit-learn", "PyTorch", "TensorFlow", "Transformers", "NLP", "Computer Vision", "MLflow", "ONNX", "Matplotlib", "Seaborn", "Power BI", "Tableau", "Excel",
    ],
    "Security & Testing": [
        "Pytest", "JUnit", "Jest", "OWASP Top 10", "SIEM", "Splunk", "Wireshark", "Nmap", "Burp Suite", "Penetration Testing", "Incident Response", "Network Security", "IAM",
    ],
    "Tools & Practices": [
        "Git", "Maven", "Gradle", "Agile", "Unit Testing", "Data Structures", "Algorithms", "System Design", "OOP",
    ],
    "Soft Skills": [
        "Communication", "Teamwork", "Team Collaboration", "Problem Solving", "Leadership", "Time Management", "Critical Thinking",
    ],
}

RELATED_SKILLS_MAP: Dict[str, List[str]] = {
    "mysql": ["postgresql", "sql", "sqlite", "sqlalchemy"],
    "postgresql": ["mysql", "sql", "sqlalchemy"],
    "fastapi": ["flask", "django", "rest apis", "python"],
    "django": ["fastapi", "flask", "python"],
    "flask": ["fastapi", "django", "python"],
    "react": ["next.js", "javascript", "typescript", "frontend"],
    "spring boot": ["java", "spring mvc", "hibernate", "jpa"],
    "docker": ["kubernetes", "ci/cd", "linux"],
    "scikit-learn": ["pandas", "numpy", "python", "pytorch", "tensorflow"],
    "pytorch": ["tensorflow", "scikit-learn", "transformers"],
}

YEARS_RE = re.compile(r"(\d+)\s*(?:\+\s*)?(?:years?|yrs?)\b", re.IGNORECASE)


class SemanticMatcher:
    """
    Semantic Resume-to-JD Matcher using a PRETRAINED Sentence Transformer (all-MiniLM-L6-v2).
    Note: all-MiniLM-L6-v2 is a pretrained embedding model (NOT trained from scratch by us).
    """

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._encoder = None
        self._load_error: Optional[str] = None

    def load(self) -> bool:
        if self._encoder is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer
            self._encoder = SentenceTransformer(self.model_name)
            self._load_error = None
            logger.info("Loaded pretrained SentenceTransformer: %s", self.model_name)
            return True
        except Exception as exc:
            self._load_error = str(exc)
            logger.warning("Could not load SentenceTransformer (%s): %s. Will use TF-IDF fallback.", self.model_name, exc)
            return False

    @property
    def is_loaded(self) -> bool:
        return self._encoder is not None

    @property
    def backend_mode(self) -> str:
        return "sentence_transformer_pretrained" if self._encoder is not None else "tfidf_cosine_fallback"

    def compute_similarity(self, resume_text: str, job_description: str) -> float:
        r_clean = clean_resume_text(resume_text)
        j_clean = clean_resume_text(job_description)
        if not r_clean or not j_clean:
            return 0.0

        if self._encoder is not None:
            embeddings = self._encoder.encode([r_clean, j_clean], normalize_embeddings=True)
            sim = float(np.dot(embeddings[0], embeddings[1]))
            return round(max(0.0, min(1.0, sim)) * 100.0, 1)

        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        mat = vec.fit_transform([r_clean, j_clean])
        sim = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
        return round(max(0.0, min(1.0, sim)) * 100.0, 1)

    @staticmethod
    def extract_skills(text: str) -> List[Dict[str, str]]:
        if not text:
            return []
        found: List[Dict[str, str]] = []
        seen = set()
        lower_text = text.lower()
        for category, skills in SKILL_TAXONOMY.items():
            for skill in skills:
                pattern = r"(?<![A-Za-z0-9])" + re.escape(skill.lower()) + r"(?![A-Za-z0-9])"
                if re.search(pattern, lower_text) and skill.lower() not in seen:
                    seen.add(skill.lower())
                    found.append({"skill_name": skill, "category": category})
        return found

    @staticmethod
    def _split_jd_required_vs_preferred(jd_text: str) -> tuple[str, str]:
        """Separate required/must-have section from preferred/nice-to-have section."""
        marker = re.search(r"(?i)\b(preferred|nice to have|bonus|good to have|optional)\b", jd_text)
        if not marker:
            return jd_text, ""
        return jd_text[: marker.start()], jd_text[marker.start() :]

    @staticmethod
    def _compute_experience_relevance(resume_text: str, jd_text: str) -> float:
        """Compare candidate experience signals (years + internship/project presence) against JD."""
        r_low = resume_text.lower()
        j_low = jd_text.lower()
        jd_years = [int(m) for m in YEARS_RE.findall(j_low)]
        res_years = [int(m) for m in YEARS_RE.findall(r_low)]

        has_practical = any(k in r_low for k in ["intern", "project", "experience", "developed", "built", "engineered"])
        if not jd_years:
            return 85.0 if has_practical else 55.0

        req_yrs = min(jd_years)
        cand_yrs = max(res_years) if res_years else (1 if "intern" in r_low else 0)
        if cand_yrs >= req_yrs:
            return 100.0
        if req_yrs <= 2 and has_practical:
            return 75.0
        return round(max(30.0, (cand_yrs / max(1, req_yrs)) * 100.0), 1)

    def match_resume_to_jd(
        self,
        resume_text: str,
        job_description: str,
        role_skills_fallback: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Compare resume and JD using:
        - Pretrained SentenceTransformer embeddings (section-weighted when preferred section exists)
        - Required vs. Preferred skill extraction
        - Experience relevance
        """
        has_jd = bool(job_description and job_description.strip())
        req_section, pref_section = self._split_jd_required_vs_preferred(job_description) if has_jd else ("", "")

        if has_jd:
            req_sim = self.compute_similarity(resume_text, req_section)
            if pref_section.strip():
                pref_sim = self.compute_similarity(resume_text, pref_section)
                semantic_pct = round(0.75 * req_sim + 0.25 * pref_sim, 1)
            else:
                semantic_pct = req_sim
        else:
            semantic_pct = 0.0

        resume_skills_objs = self.extract_skills(resume_text)
        resume_skill_names = [s["skill_name"] for s in resume_skills_objs]
        resume_lower = {s.lower(): s for s in resume_skill_names}

        if has_jd:
            req_skills = [s["skill_name"] for s in self.extract_skills(req_section)]
            pref_skills = [s["skill_name"] for s in self.extract_skills(pref_section)] if pref_section else []
            if not req_skills and role_skills_fallback:
                req_skills = list(role_skills_fallback)
        else:
            req_skills = list(role_skills_fallback or [])
            pref_skills = []

        matched: List[str] = []
        missing: List[str] = []
        related: List[str] = []
        preferred_matched: List[str] = []

        for req in req_skills:
            req_l = req.lower()
            if req_l in resume_lower:
                matched.append(req)
            else:
                rel_candidates = RELATED_SKILLS_MAP.get(req_l, [])
                if any(rc in resume_lower for rc in rel_candidates):
                    related.append(req)
                else:
                    missing.append(req)

        for pref in pref_skills:
            if pref.lower() in resume_lower and pref not in matched:
                preferred_matched.append(pref)

        skill_cov = (
            ((len(matched) + 0.5 * len(related)) / len(req_skills)) * 100.0
            if req_skills
            else semantic_pct
        )
        exp_rel = self._compute_experience_relevance(resume_text, job_description) if has_jd else 75.0

        combined_score = round(
            (0.45 * semantic_pct + 0.40 * skill_cov + 0.15 * exp_rel) if has_jd else (0.75 * skill_cov + 0.25 * exp_rel),
            1,
        )

        return {
            "semantic_similarity_score": semantic_pct,
            "skill_coverage_percentage": round(skill_cov, 1),
            "experience_relevance_score": exp_rel,
            "combined_match_score": min(100.0, combined_score),
            "matching_mode": self.backend_mode,
            "embedding_model": self.model_name if self._encoder is not None else "tfidf_fallback",
            "embedding_is_pretrained": True,
            "resume_skills": resume_skills_objs,
            "matched_skills": matched,
            "missing_skills": missing,
            "related_skills": related,
            "preferred_skills_matched": preferred_matched,
        }


_matcher_instance: Optional[SemanticMatcher] = None


def get_semantic_matcher() -> SemanticMatcher:
    global _matcher_instance
    if _matcher_instance is None:
        _matcher_instance = SemanticMatcher()
    return _matcher_instance
