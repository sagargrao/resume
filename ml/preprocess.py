import re
import unicodedata


def clean_resume_text(text: str) -> str:
    """
    Normalize and clean resume/job-description text for TF-IDF & embedding models.
    Preserves technical tokens like C++, C#, .NET, Node.js, etc.
    """
    if not isinstance(text, str):
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    # Remove URLs and email addresses to reduce PII leakage in classifier features
    normalized = re.sub(r"https?://\S+|www\.\S+", " ", normalized)
    normalized = re.sub(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", " ", normalized)
    # Collapse excessive whitespace
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized
