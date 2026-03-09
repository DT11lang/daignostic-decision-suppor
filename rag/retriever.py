"""
RAG Module
----------
1. PubMedFetcher  — calls E-utilities (ESearch → EFetch) to pull abstracts.
2. RAGIndexer     — embeds abstracts, builds FAISS + BM25 indexes.
3. HybridRetriever — scores with BM25 + cosine similarity, returns ranked snippets.
"""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import List, Dict, Any
import xml.etree.ElementTree as ET

import requests
import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

PUBMED_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EMAIL = os.getenv("PUBMED_EMAIL", "research@ve-lyra.com")
API_KEY = os.getenv("PUBMED_API_KEY", "")


# ── PubMed Fetcher ────────────────────────────────────────────────────────────

class PubMedFetcher:
    """Programmatic PubMed retrieval via E-utilities."""

    def search(self, query: str, max_results: int = 20, recency_years: int = 5) -> List[str]:
        """ESearch → return list of PMIDs."""
        params = {
            "db": "pubmed",
            "term": query,
            "retmax": max_results,
            "sort": "relevance",
            "email": EMAIL,
            "retmode": "json",
        }
        if API_KEY:
            params["api_key"] = API_KEY
        if recency_years:
            from datetime import date
            mindate = date.today().year - recency_years
            params["mindate"] = f"{mindate}/01/01"
            params["datetype"] = "pdat"

        try:
            r = requests.get(f"{PUBMED_BASE}/esearch.fcgi", params=params, timeout=15)
            r.raise_for_status()
            pmids = r.json()["esearchresult"]["idlist"]
            logger.info(f"PubMed ESearch '{query}' → {len(pmids)} PMIDs")
            return pmids
        except Exception as e:
            logger.warning(f"PubMed ESearch failed: {e}")
            return []

    def fetch_abstracts(self, pmids: List[str]) -> List[Dict]:
        """EFetch → return structured abstract dicts."""
        if not pmids:
            return []
        params = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "email": EMAIL,
        }
        if API_KEY:
            params["api_key"] = API_KEY

        try:
            r = requests.get(f"{PUBMED_BASE}/efetch.fcgi", params=params, timeout=20)
            r.raise_for_status()
            return self._parse_xml(r.text)
        except Exception as e:
            logger.warning(f"PubMed EFetch failed: {e}")
            return []

    def _parse_xml(self, xml_text: str) -> List[Dict]:
        root = ET.fromstring(xml_text)
        results = []
        for article in root.findall(".//PubmedArticle"):
            try:
                pmid = article.findtext(".//PMID", "")
                title = article.findtext(".//ArticleTitle", "")
                abstract_parts = article.findall(".//AbstractText")
                abstract = " ".join(p.text or "" for p in abstract_parts)
                year_el = article.find(".//PubDate/Year")
                year = int(year_el.text) if year_el is not None else None
                doi_el = article.find(".//ArticleId[@IdType='doi']")
                doi = doi_el.text if doi_el is not None else None
                journal = article.findtext(".//Journal/Title", "")
                authors_els = article.findall(".//Author")
                authors = "; ".join(
                    f"{a.findtext('LastName','')} {a.findtext('Initials','')}"
                    for a in authors_els[:3]
                )
                if abstract:
                    results.append({
                        "pmid": pmid,
                        "doi": doi,
                        "title": title,
                        "abstract": abstract,
                        "authors": authors,
                        "year": year,
                        "source": journal,
                        "study_type": self._guess_study_type(title + abstract),
                    })
            except Exception:
                continue
        return results

    def _guess_study_type(self, text: str) -> str:
        t = text.lower()
        if "meta-analysis" in t or "systematic review" in t:
            return "Meta/Systematic Review"
        if "randomized" in t or "randomised" in t or "rct" in t:
            return "RCT"
        if "guideline" in t or "recommendation" in t:
            return "Guideline"
        if "cohort" in t or "prospective" in t:
            return "Cohort Study"
        if "case report" in t:
            return "Case Report"
        return "Review/Other"

    def fetch_for_query(self, query: str, max_results: int = 15, recency_years: int = 5) -> List[Dict]:
        pmids = self.search(query, max_results, recency_years)
        time.sleep(0.4)   # NCBI rate limit
        return self.fetch_abstracts(pmids)


# ── Indexer ───────────────────────────────────────────────────────────────────

class RAGIndexer:
    INDEX_DIR = Path(os.getenv("INDEX_DIR", "./rag/index"))
    EMBED_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

    def __init__(self):
        self.INDEX_DIR.mkdir(parents=True, exist_ok=True)
        self._embedder: SentenceTransformer | None = None
        self._docs: List[Dict] = []
        self._bm25: BM25Okapi | None = None
        self._embeddings: np.ndarray | None = None

    def _get_embedder(self) -> SentenceTransformer:
        if self._embedder is None:
            self._embedder = SentenceTransformer(self.EMBED_MODEL)
        return self._embedder

    def _text(self, doc: Dict) -> str:
        return f"{doc.get('title','')} {doc.get('abstract','')}"

    def add_documents(self, docs: List[Dict]):
        self._docs.extend(docs)
        self._bm25 = None
        self._embeddings = None

    def build(self):
        texts = [self._text(d) for d in self._docs]
        tokenized = [t.lower().split() for t in texts]
        self._bm25 = BM25Okapi(tokenized)
        embedder = self._get_embedder()
        self._embeddings = embedder.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        self._save()
        logger.info(f"RAG index built with {len(self._docs)} documents.")

    def _save(self):
        with open(self.INDEX_DIR / "docs.json", "w") as f:
            json.dump(self._docs, f)
        np.save(str(self.INDEX_DIR / "embeddings.npy"), self._embeddings)

    def load(self):
        docs_path = self.INDEX_DIR / "docs.json"
        emb_path = self.INDEX_DIR / "embeddings.npy"
        if docs_path.exists() and emb_path.exists():
            with open(docs_path) as f:
                self._docs = json.load(f)
            self._embeddings = np.load(str(emb_path))
            tokenized = [self._text(d).lower().split() for d in self._docs]
            self._bm25 = BM25Okapi(tokenized)
            logger.info(f"RAG index loaded: {len(self._docs)} documents.")
        else:
            logger.warning("No existing RAG index found.")

    @property
    def doc_count(self) -> int:
        return len(self._docs)


# ── Hybrid Retriever ──────────────────────────────────────────────────────────

class HybridRetriever:
    ALPHA = 0.5   # weight for vector score vs BM25

    def __init__(self, indexer: RAGIndexer):
        self.indexer = indexer

    def retrieve(self, query: str, top_k: int = 8) -> List[Dict]:
        if not self.indexer._docs:
            self.indexer.load()
        if not self.indexer._docs:
            return []

        embedder = self.indexer._get_embedder()
        q_emb = embedder.encode([query], normalize_embeddings=True)[0]

        # Vector scores
        vec_scores = (self.indexer._embeddings @ q_emb).tolist()

        # BM25 scores
        bm25_raw = self.indexer._bm25.get_scores(query.lower().split())
        bm25_max = max(bm25_raw) if max(bm25_raw) > 0 else 1
        bm25_scores = (bm25_raw / bm25_max).tolist()

        combined = [
            self.ALPHA * v + (1 - self.ALPHA) * b
            for v, b in zip(vec_scores, bm25_scores)
        ]

        ranked = sorted(enumerate(combined), key=lambda x: x[1], reverse=True)[:top_k]
        results = []
        for idx, score in ranked:
            doc = dict(self.indexer._docs[idx])
            doc["retrieval_score"] = round(score, 4)
            # Extract best sentence as quote
            doc["quote"] = self._best_sentence(doc.get("abstract", ""), query)
            results.append(doc)

        return results

    def _best_sentence(self, text: str, query: str) -> str:
        """Return the sentence from text most relevant to query (simple overlap)."""
        if not text:
            return ""
        sentences = [s.strip() for s in text.replace("\n", " ").split(".") if len(s.strip()) > 20]
        if not sentences:
            return text[:200]
        q_words = set(query.lower().split())
        scored = [(len(q_words & set(s.lower().split())), s) for s in sentences]
        best = max(scored, key=lambda x: x[0])[1]
        return best[:300]


# Singletons
pubmed_fetcher = PubMedFetcher()
rag_indexer = RAGIndexer()
retriever = HybridRetriever(rag_indexer)
