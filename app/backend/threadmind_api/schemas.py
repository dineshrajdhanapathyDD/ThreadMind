"""Typed request/response models for the ThreadMind API."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

RecordId = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")


class ResearchRecord(BaseModel):
    id: str = RecordId
    text: str = Field(min_length=10, max_length=8000)
    title: str | None = Field(default=None, max_length=300)
    record_type: str | None = Field(default=None, max_length=60)
    year: int | None = Field(default=None, ge=1800, le=2100)
    synthetic: bool | None = None


class ValidateRequest(BaseModel):
    records: list[dict[str, Any]] | None = Field(default=None, max_length=50)
    reconstruction: dict[str, Any] | None = None


class Issue(BaseModel):
    level: Literal["error", "warning"]
    code: str
    message: str


class ValidateResponse(BaseModel):
    valid: bool
    record_count: int
    issues: list[Issue]
    reconstruction_checked: bool = False


class AnalyzeRequest(BaseModel):
    records: list[ResearchRecord] = Field(min_length=3, max_length=6)
    model: Literal["baseline", "threadmind"] = "threadmind"


class JobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    model: str
    created_at: str
    error: str | None = None


class JobResult(BaseModel):
    job_id: str
    model: str
    reconstruction: dict[str, Any]
    generated_live: bool = True


class DatasetValidateRequest(BaseModel):
    content: str = Field(max_length=20_000_000)
    filename: str | None = None
