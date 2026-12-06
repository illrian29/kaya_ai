"""Strict Pydantic schemas for SiteGuard inputs, outputs, citations, and safety gates."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

VerificationStatus = Literal[
    "PASS",
    "FAIL_MISMATCH",
    "FAIL_SHORTAGE",
    "FAIL_CLASH",
    "HUMAN_REVIEW_REQUIRED",
]


class SourceCitation(BaseModel):
    """Exact provenance link for every claim made by SiteGuard."""

    system: str = Field(..., description="Source system (e.g. purchase_orders, floorplan, schedule, photo, audio)")
    record_id: str = Field(..., description="Exact ID (e.g. PO-2026-101, DWG-MEP-04, SCH-302)")
    location: str = Field(..., description="Exact line, row, zone, filename, or timestamp")
    detail: str = Field(..., description="Verified fact from this source")


class ExtractedVisualData(BaseModel):
    """Raw perception output from a site photo (never trusted without deterministic verification)."""

    sku: str | None = None
    serial_number: str | None = None
    po_id: str | None = None
    observed_count: int | None = None
    damage_detected: bool = False
    raw_text: str = ""
    clarity_score: int = Field(0, ge=0, le=100)
    mode: str = "offline_local"
    model_used: str = "local-pillow-parser"
    estimated_cost_usd: float = 0.0


class ExtractedVoiceDecision(BaseModel):
    """Structured decision parsed from a site-walk voice recording or transcript."""

    timestamp: str = "00:00"
    action: str
    item_query: str | None = None
    from_room: str | None = None
    to_room: str | None = None
    target_floor: int | None = None
    target_date: str | None = None
    raw_segment: str = ""


class VerificationResult(BaseModel):
    """Standard structured JSON response returned to Amber by every SiteGuard tool."""

    status: VerificationStatus
    summary: str
    recommended_action: str
    confidence: int = Field(..., ge=0, le=100)
    needs_human_review: bool
    review_reason: str | None = None
    sources: list[SourceCitation] = Field(default_factory=list)
    findings: dict[str, Any] = Field(default_factory=dict)
    model_used: str
    latency_ms: int = Field(..., ge=0)
    estimated_cost_usd: float = Field(..., ge=0.0)
    device_id: str
