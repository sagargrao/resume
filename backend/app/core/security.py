import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ALGORITHM = "HS256"

# Patterns commonly used in prompt injection attacks inside documents
INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"(?i)disregard\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"(?i)system\s*:\s*you\s+are\s+now",
    r"(?i)override\s+(system|scoring|rubric|instructions)",
    r"(?i)give\s+(this\s+resume|me|the\s+candidate)\s+a?\s*100(\s*/\s*100)?",
    r"(?i)output\s+only\s+json\s+with\s+score\s*100",
    r"(?i)<\s*/?\s*system\s*>",
    r"(?i)<\s*/?\s*resume_data\s*>",
]


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str | int, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed JWT access token."""
    settings = get_settings()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {"sub": str(subject), "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    """Decode and validate a JWT access token, returning the subject (user_id) or None."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except jwt.PyJWTError:
        return None


def sanitize_filename(filename: str) -> str:
    """Sanitize an uploaded filename to prevent path traversal and unsafe characters."""
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    cleaned = cleaned.strip("._") or "resume.pdf"
    if not cleaned.lower().endswith(".pdf"):
        cleaned = f"{cleaned}.pdf"
    return cleaned[:180]


def generate_secure_storage_name(sanitized_name: str) -> str:
    """Generate a collision-free, non-guessable storage filename."""
    token = uuid.uuid4().hex
    return f"{token}_{sanitized_name}"


def detect_prompt_injection(text: str) -> list[str]:
    """Detect suspicious prompt-injection phrases inside untrusted resume text."""
    findings: list[str] = []
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, text):
            findings.append(pattern)
    return findings


def neutralize_untrusted_text(text: str) -> str:
    """Escape delimiter tags in untrusted resume text so it cannot break prompt boundaries."""
    sanitized = text.replace("</resume_data>", "[/resume_data]")
    sanitized = sanitized.replace("<resume_data>", "[resume_data]")
    sanitized = re.sub(r"(?i)</?system>", "[system_tag_stripped]", sanitized)
    return sanitized
