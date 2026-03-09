"""
Ve-Lyra Labs — DDS FastAPI Backend
"""
from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
import aiofiles

from models.schemas import AnalyzeRequest, DDSReport, HealthResponse, PatientContext, Vitals
from agents.orchestrator import orchestrator
from utils.pdf_generator import generate_pdf

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "./uploads"))
REPORT_DIR = Path(os.getenv("REPORT_DIR", "./reports"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000").split(",")

app = FastAPI(
    title="Ve-Lyra DDS API",
    description="Agentic Diagnostic Decision Support for Chest X-rays",
    version="0.1.0",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS + ["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(status="ok")


# ── Main analysis endpoint ────────────────────────────────────────────────────

@app.post("/analyze-case", response_model=DDSReport)
async def analyze_case(
    case_id: str = Form(default_factory=lambda: str(uuid.uuid4())),
    age: int = Form(None),
    sex: str = Form(None),
    chief_complaint: str = Form(None),
    hpi: str = Form(None),
    pmh: str = Form(None),
    meds: str = Form(None),         # comma-separated
    allergies: str = Form(None),
    bp: str = Form(None),
    hr: int = Form(None),
    rr: int = Form(None),
    spo2: float = Form(None),
    temp: float = Form(None),
    labs_json: str = Form(None),    # JSON string
    recency_years: int = Form(5),
    max_citations: int = Form(8),
    image: UploadFile = File(None),
):
    # Save uploaded image
    image_path = None
    if image and image.filename:
        suffix = Path(image.filename).suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".dcm"}:
            raise HTTPException(status_code=400, detail="Unsupported image format.")
        image_path = str(UPLOAD_DIR / f"{case_id}{suffix}")
        async with aiofiles.open(image_path, "wb") as f:
            content = await image.read()
            if len(content) > 50 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="Image exceeds 50 MB limit.")
            await f.write(content)
        logger.info(f"Saved image: {image_path}")

    import json as _json
    labs = {}
    if labs_json:
        try:
            labs = _json.loads(labs_json)
        except Exception:
            pass

    patient = PatientContext(
        age=age, sex=sex,
        chief_complaint=chief_complaint,
        hpi=hpi, pmh=pmh,
        meds=[m.strip() for m in meds.split(",")] if meds else [],
        allergies=[a.strip() for a in allergies.split(",")] if allergies else [],
        vitals=Vitals(BP=bp, HR=hr, RR=rr, SpO2=spo2, Temp=temp),
        labs=labs,
    )

    try:
        report = orchestrator.run(
            case_id=case_id,
            patient=patient,
            image_path=image_path,
            preferences={"recency_years": recency_years, "max_citations": max_citations},
        )
    except Exception as e:
        logger.exception("Orchestration failed")
        raise HTTPException(status_code=500, detail=str(e))

    return report


# ── PDF export ────────────────────────────────────────────────────────────────

@app.post("/export-pdf")
async def export_pdf(report: DDSReport):
    try:
        pdf_bytes = generate_pdf(report)
    except Exception as e:
        logger.exception("PDF generation failed")
        raise HTTPException(status_code=500, detail=str(e))

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=dds_report_{report.case_id}.pdf"},
    )


# ── Seed RAG index ────────────────────────────────────────────────────────────

@app.post("/admin/seed-index")
async def seed_index(background_tasks: BackgroundTasks, queries: list[str] = None):
    """Seed the RAG index with PubMed abstracts for common CXR pathologies."""
    default_queries = [
        "pneumothorax chest X-ray management",
        "pulmonary edema radiograph diagnosis",
        "pneumonia chest radiograph differential",
        "pleural effusion diagnosis imaging",
        "cardiomegaly chest X-ray heart failure",
        "atelectasis chest X-ray causes",
        "lung consolidation imaging diagnosis",
        "acute respiratory distress syndrome ARDS",
    ]
    q = queries or default_queries

    def _seed():
        from rag.retriever import pubmed_fetcher, rag_indexer
        import time
        all_docs = []
        seen = set()
        for query in q:
            docs = pubmed_fetcher.fetch_for_query(query, max_results=15)
            for d in docs:
                if d["pmid"] not in seen:
                    seen.add(d["pmid"])
                    all_docs.append(d)
            time.sleep(0.4)
        rag_indexer.add_documents(all_docs)
        rag_indexer.build()
        logger.info(f"Seeded index with {len(all_docs)} abstracts.")

    background_tasks.add_task(_seed)
    return {"status": "seeding started", "queries": q}
