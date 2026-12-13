from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class ResumeUploadResponse(BaseModel):
    resume_id: int
    original_filename: str
    file_size_bytes: int
    page_count: int
    extraction_method: str
    character_count: int
    text_preview: str
    uploaded_at: datetime


class ResumeDeleteResponse(BaseModel):
    deleted: bool
    resume_id: int
    message: str
