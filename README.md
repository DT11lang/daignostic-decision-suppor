# Ve-Lyra Labs — Agentic Diagnostic Decision Support (DDS)

> ⚠️ **RESEARCH & EDUCATION ONLY** — Not a medical device. Not FDA-cleared. Not for clinical use.

---

## Overview

A multi-agent AI web portal that analyses chest X-rays (CXR) and patient context to produce grounded clinical decision-support reports with:

- **Top 3–5 differentials** with ICD-10 codes and rationale
- **Imaging findings** (structured JSON) with bounding-box overlays
- **Red flags** (urgent/emergent considerations)
- **Next steps** (investigations, referrals)
- **Inline citations** from live PubMed E-utilities retrieval
- **PDF export** with overlays + citations + disclaimers

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        React Frontend                           │
│  Upload Widget │ Case Form │ Report View │ Overlays │ PDF Export │
└───────────────────────────┬─────────────────────────────────────┘
                            │ multipart/form-data
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend                               │
│                  POST /analyze-case                             │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Orchestrator Agent                            │
│     Plans workflow · Routes agents · Builds DDSReport           │
└──┬──────────────┬──────────────┬──────────────┬────────────────┘
   │              │              │              │
   ▼              ▼              ▼              ▼
┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────────────┐
│  Vision  │ │Retrieval │ │Diagnosis │ │Citation Verifier      │
│  Agent   │ │  Agent   │ │  Agent   │ │+ Safety Agent         │
│          │ │          │ │          │                          │
│TorchXRay │ │PubMed    │ │Groq      │ │PHI check · Dosing     │
│Vision    │ │E-utils   │ │LLaMA-3   │ │guardrails · Disclaimer│
│DenseNet  │ │BM25+FAISS│ │70B       │                          │
│14 labels │ │Hybrid RAG│ │          │                          │
└──────────┘ └──────────┘ └──────────┘ └──────────────────────┘
```

### Agent Responsibilities

| Agent | Role | Tech |
|-------|------|------|
| **Orchestrator** | Plans pipeline, routes, retries, assembles DDSReport | Custom Python |
| **Vision** | CXR pathology detection + bounding-box overlays | TorchXRayVision DenseNet-121 |
| **Retrieval** | Hybrid BM25 + vector search over live PubMed abstracts | FAISS + rank-bm25 + SentenceTransformers |
| **Diagnosis** | Differentials + ICD-10 + red flags + citations | Groq LLaMA-3 70B |
| **Citation Verifier** | Validates every inline [N] ref maps to a snippet | Rule-based regex |
| **Safety** | PHI detection, dosing guardrails, disclaimers | Regex + policy rules |

---

## Tech Stack

- **Backend:** FastAPI + Python 3.11
- **Vision:** TorchXRayVision (DenseNet-121, CPU-compatible)
- **LLM:** Groq API (LLaMA-3 70B)
- **RAG:** PubMed E-utilities → FAISS + BM25 hybrid
- **Frontend:** React 18 + Vite + TailwindCSS
- **PDF:** ReportLab
- **Infra:** Docker + docker-compose

---

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+
- Docker + docker-compose (optional)
- Groq API key (free at [console.groq.com](https://console.groq.com))

### 1. Clone & configure

```bash
git clone <repo-url>
cd ve-lyra-dds

cp .env.template .env
# Edit .env: add GROQ_API_KEY and PUBMED_EMAIL
```

### 2. Backend

```bash
pip install -r requirements.txt

# Seed RAG index (downloads ~300 PubMed abstracts)
python -c "
import asyncio, httpx
# Start server first, then:
# curl -X POST http://localhost:8000/admin/seed-index
"

uvicorn api.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd ui
npm install
npm run dev        # http://localhost:5173
```

### 4. Docker (full stack)

```bash
cp .env.template .env
# Fill in GROQ_API_KEY

docker-compose up --build
# Frontend: http://localhost:3000
# Backend:  http://localhost:8000
# API docs: http://localhost:8000/docs
```

---

## Usage

1. **Navigate** to `http://localhost:3000`
2. **Upload** a CXR image (PNG/JPEG or DICOM)
3. **Fill** the patient context form (chief complaint, vitals, labs, meds)
4. **Click** "Analyse Case"
5. **Review** the report: findings → differentials → red flags → citations
6. Toggle **imaging overlays** and **explain ranking** for explainability
7. **Export PDF** for your records

---

## Seed RAG Index

After starting the backend, seed the knowledge base:

```bash
curl -X POST http://localhost:8000/admin/seed-index
```

This fetches ~120-200 PubMed abstracts for common CXR pathologies and builds the FAISS + BM25 index.

---

## Dataset References

| Dataset | Description | Link |
|---------|-------------|------|
| NIH ChestX-ray14 | 112k CXR PNG, 14 labels | [cloud.google.com](https://cloud.google.com/healthcare-api/docs/resources/public-datasets/nih-chest) |
| CheXpert | 224k CXR with reports + uncertainty | [arxiv.org/abs/1901.07031](https://arxiv.org/abs/1901.07031) |
| VinDr-CXR | 18k CXR with radiologist bbox | [physionet.org](https://physionet.org/content/vindr-cxr/) |

---

## Project Structure

```
ve-lyra-dds/
├── agents/
│   ├── orchestrator.py       # Master coordinator
│   ├── vision_agent.py       # TorchXRayVision CXR analysis
│   ├── retrieval_agent.py    # PubMed + hybrid RAG
│   ├── diagnosis_agent.py    # Groq LLM reasoning
│   └── safety_agents.py      # Citation verifier + safety
├── rag/
│   └── retriever.py          # PubMedFetcher, RAGIndexer, HybridRetriever
├── api/
│   └── main.py               # FastAPI application
├── models/
│   └── schemas.py            # Pydantic data models
├── utils/
│   └── pdf_generator.py      # ReportLab PDF export
├── ui/                       # React frontend
│   ├── src/
│   │   ├── pages/            # HomePage, AnalyzePage, ReportPage
│   │   └── components/       # Layout
│   └── package.json
├── sample_data/
│   ├── vignettes.json        # 10 synthetic patient cases
│   └── traces/               # Sample agent trace JSONL
├── infra/
│   ├── Dockerfile.backend
│   └── Dockerfile.frontend
├── openapi.yaml              # OpenAPI 3.1 spec
├── docker-compose.yml
├── requirements.txt
└── .env.template
```

---

## Security & Compliance

- **No PHI**: Never upload real patient images. System includes de-identification warnings.
- **No secrets in repo**: All credentials via `.env` (`.gitignore`d)
- **TLS**: In production, terminate at reverse proxy (nginx/Caddy)
- **Disclaimer**: "Not a medical device" banner on all pages and PDF exports
- **Dosing guardrail**: Safety agent flags any dosing instructions not directly quoted from guidelines

---

## Model Configs

| Component | Model | Notes |
|-----------|-------|-------|
| Vision | `densenet121-res224-all` | TorchXRayVision, CPU-compatible |
| Embeddings | `all-MiniLM-L6-v2` | SentenceTransformers, 384-dim |
| LLM | `llama3-70b-8192` | Groq API, ~3-4s inference |

To switch LLM, set `GROQ_MODEL` in `.env`:
```
GROQ_MODEL=mixtral-8x7b-32768   # faster, lower quality
GROQ_MODEL=llama3-70b-8192      # recommended
```

---

## Observability

Agent traces are saved as JSONL per case:
```
sample_data/traces/<case_id>.jsonl
```

Each line records: agent name, timestamp, inputs/outputs, latency.

The report UI includes a collapsible **Agent Trace Log** panel.

---

## Disclaimer

This system is a **research prototype** built for educational purposes.

- It is **NOT** a medical device
- It is **NOT** FDA-cleared or CE-marked
- It **MUST NOT** be used for clinical decision-making
- Always consult a qualified, licensed clinician

© 2025 Ve-Lyra Labs — Research Prototype
