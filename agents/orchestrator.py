"""
Orchestrator Agent
------------------
Plans and routes between Vision → Retrieval → Diagnosis → Verification → Safety.
Builds the final DDSReport and agent trace log.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from pathlib import Path
from typing import Dict, List, Optional

from models.schemas import (
    DDSReport, ImagingFindings, PathologyFinding,
    Overlay, Differential, Citation, PatientContext,
)
from agents.vision_agent import run_vision_agent
from agents.retrieval_agent import retrieval_agent
from agents.diagnosis_agent import diagnosis_agent
from agents.safety_agents import citation_verifier, safety_agent

logger = logging.getLogger(__name__)

TRACE_DIR = Path("./sample_data/traces")
TRACE_DIR.mkdir(parents=True, exist_ok=True)


class OrchestratorAgent:

    def run(
        self,
        case_id: str,
        patient: PatientContext,
        image_path: Optional[str],
        preferences: Dict,
    ) -> DDSReport:
        traces = []
        t_total = time.time()

        def trace(agent: str, data: Dict):
            entry = {"agent": agent, "timestamp": time.time(), **data}
            traces.append(entry)
            logger.info(f"[TRACE] {agent}: {list(data.keys())}")

        # ── Step 1: Vision ────────────────────────────────────────────────────
        if image_path:
            logger.info("Running Vision Agent…")
            vision_result = run_vision_agent(image_path)
            trace("VisionAgent", vision_result)
            findings_raw = vision_result.get("findings", {})
            overlays_raw = vision_result.get("overlays", [])
        else:
            logger.warning("No image provided — skipping Vision Agent.")
            findings_raw = {}
            overlays_raw = []
            trace("VisionAgent", {"skipped": True, "reason": "no image"})

        # ── Step 2: Retrieval ─────────────────────────────────────────────────
        logger.info("Running Retrieval Agent…")
        clinical_terms = _build_clinical_terms(patient)
        retrieval_result = retrieval_agent.run(
            clinical_terms=clinical_terms,
            findings=findings_raw,
            max_citations=preferences.get("max_citations", 8),
            recency_years=preferences.get("recency_years", 5),
        )
        snippets = retrieval_result.get("snippets", [])
        trace("RetrievalAgent", {
            "snippets_count": len(snippets),
            "total_fetched": retrieval_result.get("total_fetched"),
            "latency_s": retrieval_result.get("latency_s"),
            "snippet_ids": [s.get("pmid") for s in snippets],
        })

        # ── Step 3: Diagnosis ─────────────────────────────────────────────────
        logger.info("Running Diagnosis Agent…")
        dx_result = diagnosis_agent.run(
            patient=patient.model_dump(),
            findings=findings_raw,
            snippets=snippets,
        )
        trace("DiagnosisAgent", {
            "differentials_count": len(dx_result.get("differentials", [])),
            "latency_s": dx_result.get("latency_s"),
        })

        # ── Step 4: Citation Verifier ─────────────────────────────────────────
        logger.info("Running Citation Verifier…")
        cv_result = citation_verifier.run(
            differentials=dx_result.get("differentials", []),
            snippets=snippets,
        )
        trace("CitationVerifier", cv_result)

        # ── Step 5: Safety ────────────────────────────────────────────────────
        logger.info("Running Safety Agent…")
        report_text = json.dumps(dx_result)
        safety_result = safety_agent.run(report_text, image_path or "")
        trace("SafetyAgent", safety_result)

        # ── Assemble report ───────────────────────────────────────────────────
        imaging_findings = ImagingFindings(
            findings={
                k: PathologyFinding(
                    prob=v.get("prob", 0),
                    laterality=v.get("laterality"),
                    size=v.get("size"),
                    overlay_id=v.get("overlay_id"),
                )
                for k, v in findings_raw.items()
            },
            raw_probabilities={k: v.get("prob", 0) for k, v in findings_raw.items()},
        )

        differentials = [
            Differential(
                rank=d.get("rank", i + 1),
                dx=d.get("dx", "Unknown"),
                icd10=d.get("icd10", "Z00.00"),
                rationale=d.get("rationale", ""),
                support=d.get("support", []),
            )
            for i, d in enumerate(dx_result.get("differentials", []))
        ]

        citations = [
            Citation(
                id=f"s{i+1}",
                pmid=s.get("pmid"),
                doi=s.get("doi"),
                title=s.get("title"),
                authors=s.get("authors"),
                year=s.get("year"),
                source=s.get("source"),
                study_type=s.get("study_type"),
                quote=s.get("quote", ""),
                url=f"https://pubmed.ncbi.nlm.nih.gov/{s.get('pmid')}/" if s.get("pmid") else None,
            )
            for i, s in enumerate(snippets)
        ]

        overlays = [
            Overlay(
                overlay_id=o.get("overlay_id", f"ovl_{uuid.uuid4().hex[:6]}"),
                type=o.get("type", "bbox"),
                label=o.get("label", ""),
                coords=o.get("coords", [0, 0, 1, 1]),
                confidence=o.get("confidence", 0.0),
            )
            for o in overlays_raw
        ]

        report = DDSReport(
            case_id=case_id,
            imaging_findings=imaging_findings,
            differentials=differentials,
            red_flags=dx_result.get("red_flags", []),
            next_steps=dx_result.get("next_steps", []),
            citations=citations,
            overlays=overlays,
            groundedness_note=cv_result.get("groundedness_note"),
            disclaimer=safety_result.get("disclaimer", safety_agent.DISCLAIMER),
            agent_traces=traces,
        )

        # Save trace JSONL
        trace_path = TRACE_DIR / f"{case_id}.jsonl"
        with open(trace_path, "w") as f:
            for t in traces:
                f.write(json.dumps(t) + "\n")

        total_time = round(time.time() - t_total, 2)
        logger.info(f"Orchestration complete for {case_id} in {total_time}s")
        return report


def _build_clinical_terms(patient: PatientContext) -> List[str]:
    terms = []
    if patient.chief_complaint:
        terms.append(patient.chief_complaint)
    if patient.hpi:
        terms.append(patient.hpi[:100])
    # Key lab flag terms
    if patient.labs:
        if patient.labs.get("D_dimer", 0) > 500:
            terms.append("pulmonary embolism D-dimer")
        if patient.labs.get("troponin", 0) > 0.04:
            terms.append("myocardial infarction troponin")
    if patient.vitals:
        if patient.vitals.SpO2 and patient.vitals.SpO2 < 92:
            terms.append("hypoxemia respiratory failure chest X-ray")
    return terms or ["chest X-ray differential diagnosis"]


orchestrator = OrchestratorAgent()
