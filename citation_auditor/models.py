"""Shared Pydantic types for the audit pipeline."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel

from citation_auditor.arxiv import Paper


class Verdict(str, Enum):
    SUPPORTS = "SUPPORTS"
    MISREPRESENTS = "MISREPRESENTS"
    METADATA_ERROR = "METADATA_ERROR"
    NOT_FOUND = "NOT_FOUND"
    UNVERIFIABLE = "UNVERIFIABLE"


class Citation(BaseModel):
    title: str
    authors: list[str]
    year: int


class JudgeOutput(BaseModel):
    """What the LLM may say. It cannot emit METADATA_ERROR or NOT_FOUND; only code decides those."""
    label: Literal["SUPPORTS", "MISREPRESENTS", "UNVERIFIABLE"]
    quote: str = ""
    reason: str = ""


class AuditResult(BaseModel):
    verdict: Verdict
    reason: str
    quote: str | None = None
    paper: Paper | None = None
    metadata_issues: list[str] = []
