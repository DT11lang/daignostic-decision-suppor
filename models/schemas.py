"""
Pydantic schemas shared across agents and API.
"""
from __future__ import annotations
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ── Imaging ──────────────────────────────────────────────────────────────────

class PathologyFinding(BaseModel):
    prob: float = Field(..., ge=0.0, le=1.0)
    laterality: Optional[str] = None
    size: Optional[str] = None
    overlay_id: Optional[str] = None

class ImagingFindings(BaseModel):
    findings: Dict[str, PathologyFinding] = {}
    raw_probabilities: Dict[str, float] = {}

class Overlay(BaseModel):
    overlay_id: str
    type: str = "bbox"
    label: str
    coords: List[float]          # [x, y, w, h] normalised 0-1
    confidence: float


# ── Literature ────────────────────────────────────────────────────────────────

class Citation(BaseModel):
    id: str
    pmid: Optional[str] = None
    doi: Optional[str] = None
    title: Optional[str] = None
    authors: Optional[str] = None
    year: Optional[int] = None
    source: Optional[str] = None
    study_type: Optional[str] = None   # Guideline/Meta/RCT/CaseReport/Review
    quote: str
    url: Optional[str] = None


# ── Clinical ──────────────────────────────────────────────────────────────────

class Vitals(BaseModel):
    BP: Optional[str] = None
    HR: Optional[int] = None
    RR: Optional[int] = None
    SpO2: Optional[float] = None
    Temp: Optional[float] = None

class PatientContext(BaseModel):
    age: Optional[int] = None
    sex: Optional[str] = None
    chief_complaint: Optional[str] = None
    hpi: Optional[str] = None
    vitals: Optional[Vitals] = None
    labs: Optional[Dict[str, Any]] = None
    meds: Optional[List[str]] = None
    allergies: Optional[List[str]] = None
    pmh: Optional[str] = None


# ── Differentials ─────────────────────────────────────────────────────────────

class Differential(BaseModel):
    rank: int
    dx: str
    icd10: str
    rationale: str
    support: List[str] = []          # citation IDs


# ── Report ────────────────────────────────────────────────────────────────────

class DDSReport(BaseModel):
    case_id: str
    imaging_findings: ImagingFindings
    differentials: List[Differential]
    red_flags: List[str]
    next_steps: List[str]
    citations: List[Citation]
    overlays: List[Overlay]
    groundedness_note: Optional[str] = None
    disclaimer: str = (
        "⚠️ RESEARCH / EDUCATION ONLY — Not a medical device. "
        "Not for clinical decision-making. Always consult a qualified clinician."
    )
    agent_traces: List[Dict[str, Any]] = []


# ── API request/response ──────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    case_id: str
    patient_context: PatientContext
    preferences: Dict[str, Any] = {"recency_years": 5, "max_citations": 8}

class HealthResponse(BaseModel):
    status: str
    version: str = "0.1.0"
