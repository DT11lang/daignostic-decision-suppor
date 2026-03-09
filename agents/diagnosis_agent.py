"""
Diagnosis / Reasoning Agent
----------------------------
Calls Groq (LLaMA-3 70B) with structured prompt to produce:
  - Top 3-5 differentials with ICD-10 + rationale
  - Red flags
  - Next steps / investigations
  - Inline [#] citations referencing retrieved snippets
"""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Dict, List

from groq import Groq

logger = logging.getLogger(__name__)

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama3-70b-8192")


SYSTEM_PROMPT = """You are an expert clinical decision-support AI assisting radiologists and physicians.
Your role is to synthesise imaging findings, patient context, and evidence snippets into a structured diagnostic report.

RULES (non-negotiable):
1. Output ONLY valid JSON — no prose, no markdown fences.
2. Provide 3-5 ranked differentials, each with ICD-10 code, rationale, and inline citation refs like [1][2].
3. Every claim in rationale MUST reference at least one snippet by its [index].
4. Include red_flags list (urgent/emergent considerations).
5. Include next_steps list (investigations / referrals).
6. No medication dosing unless directly quoted from a retrieved guideline snippet.
7. Always include disclaimer: "Research/education only. Not for clinical use."

JSON schema:
{
  "differentials": [
    {
      "rank": 1,
      "dx": "Diagnosis name",
      "icd10": "X00.0",
      "rationale": "Clinical reasoning with [1][2] citations...",
      "support": ["snippet_id_1", "snippet_id_2"]
    }
  ],
  "red_flags": ["..."],
  "next_steps": ["..."],
  "summary": "Brief 2-sentence clinical summary"
}"""


def _build_user_prompt(patient: Dict, findings: Dict, snippets: List[Dict]) -> str:
    snippets_text = "\n".join(
        f"[{i+1}] PMID:{s.get('pmid','N/A')} ({s.get('year','?')}) {s.get('source','')}: "
        f"{s.get('quote','')}"
        for i, s in enumerate(snippets)
    )

    findings_text = json.dumps(
        {k: {"prob": v.get("prob"), "laterality": v.get("laterality"), "size": v.get("size")}
         for k, v in findings.items()},
        indent=2
    )

    return f"""=== PATIENT CONTEXT ===
Age: {patient.get('age','?')} | Sex: {patient.get('sex','?')}
Chief Complaint: {patient.get('chief_complaint','Not provided')}
HPI: {patient.get('hpi','Not provided')}
Vitals: {json.dumps(patient.get('vitals',{}))}
Labs: {json.dumps(patient.get('labs',{}))}
Medications: {', '.join(patient.get('meds', [])) or 'None'}
PMH: {patient.get('pmh','Not provided')}

=== IMAGING FINDINGS (from Vision Agent) ===
{findings_text}

=== EVIDENCE SNIPPETS (from Retrieval Agent) ===
{snippets_text}

Generate the diagnostic decision-support report as JSON per the schema."""


class DiagnosisAgent:
    def __init__(self):
        self._client: Groq | None = None

    def _get_client(self) -> Groq:
        if self._client is None:
            self._client = Groq(api_key=os.getenv("GROQ_API_KEY"))
        return self._client

    def run(self, patient: Dict, findings: Dict, snippets: List[Dict]) -> Dict:
        t0 = time.time()
        client = self._get_client()

        user_prompt = _build_user_prompt(patient, findings, snippets)

        try:
            response = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=2048,
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content
            result = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error from Groq: {e}")
            result = _fallback_result(findings)
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            result = _fallback_result(findings)

        latency = round(time.time() - t0, 2)
        result["latency_s"] = latency
        logger.info(f"Diagnosis agent done in {latency}s — {len(result.get('differentials',[]))} differentials")
        return result


def _fallback_result(findings: Dict) -> Dict:
    top = sorted(findings.items(), key=lambda x: x[1].get("prob", 0), reverse=True)
    differentials = [
        {
            "rank": i + 1,
            "dx": label,
            "icd10": "J98.4",
            "rationale": f"Detected with probability {v.get('prob',0):.2f} on CXR analysis.",
            "support": [],
        }
        for i, (label, v) in enumerate(top[:3])
    ]
    return {
        "differentials": differentials,
        "red_flags": ["Clinical correlation required — automated analysis only"],
        "next_steps": ["Consult radiologist", "Clinical evaluation"],
        "summary": "Automated fallback — LLM unavailable.",
    }


diagnosis_agent = DiagnosisAgent()
