"""
Retrieval Agent
---------------
Given a set of clinical terms / findings, fetches live PubMed abstracts,
augments the local index, and returns ranked evidence snippets.
"""
from __future__ import annotations

import logging
import time
from typing import List, Dict

from rag.retriever import pubmed_fetcher, rag_indexer, retriever

logger = logging.getLogger(__name__)


class RetrievalAgent:
    def run(
        self,
        clinical_terms: List[str],
        findings: Dict[str, dict],
        max_citations: int = 8,
        recency_years: int = 5,
    ) -> Dict:
        t0 = time.time()

        # Build search queries from top findings + clinical context
        queries = list(clinical_terms)
        top_findings = sorted(findings.items(), key=lambda x: x[1].get("prob", 0), reverse=True)[:3]
        for label, _ in top_findings:
            queries.append(f"{label} chest X-ray diagnosis management")
        queries.append("chest radiograph differential diagnosis emergency")

        all_docs: List[Dict] = []
        seen_pmids = set()

        for query in queries[:4]:   # limit to 4 live queries to respect rate limits
            docs = pubmed_fetcher.fetch_for_query(query, max_results=10, recency_years=recency_years)
            for d in docs:
                if d["pmid"] not in seen_pmids:
                    seen_pmids.add(d["pmid"])
                    all_docs.append(d)
            time.sleep(0.35)

        if all_docs:
            rag_indexer.add_documents(all_docs)
            rag_indexer.build()

        # Retrieve top snippets
        combined_query = " ".join(clinical_terms + [f[0] for f in top_findings])
        snippets = retriever.retrieve(combined_query, top_k=max_citations)

        latency = round(time.time() - t0, 2)
        logger.info(f"Retrieval agent done: {len(snippets)} snippets, {latency}s")

        return {
            "snippets": snippets,
            "total_fetched": len(all_docs),
            "latency_s": latency,
        }


retrieval_agent = RetrievalAgent()
