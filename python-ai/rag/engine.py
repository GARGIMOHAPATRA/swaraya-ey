"""Hybrid Domain-Isolated RAG engine for SWARAYA.
Combines pure-Python BM25 lexical scoring + scikit-learn TF-IDF cosine similarity
via Reciprocal Rank Fusion (RRF).
Strictly isolates knowledge domains and refuses to fabricate citations when no source matches.
"""
from __future__ import annotations

import math
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

_KB_ROOT = Path(__file__).resolve().parents[2] / "knowledge-bases"

_DOMAIN_DIRS = {
    "nursing": "nursing",
    "healthcare": "healthcare",
    "agriculture": "agriculture",
    "veterinary": "veterinary",
    "general_field": "task-instructions",
    "task-instructions": "task-instructions",
}

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "of", "to", "for",
    "and", "or", "by", "with", "at", "from", "as", "it", "this", "that", "be", "can",
    "do", "does", "what", "how", "when", "where", "which", "should", "must", "any",
}


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS and len(t) > 1]


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    clean = " ".join(text.split())
    if not clean:
        return []
    chunks = []
    start = 0
    while start < len(clean):
        end = start + chunk_size
        chunks.append(clean[start:end])
        if end >= len(clean):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _bm25_scores(query_tokens: list[str], doc_tokens_list: list[list[str]], k1: float = 1.5, b: float = 0.75) -> list[float]:
    n_docs = len(doc_tokens_list)
    if not n_docs or not query_tokens:
        return [0.0] * n_docs
    avg_dl = sum(len(d) for d in doc_tokens_list) / max(1, n_docs)
    df: Counter[str] = Counter()
    for d in doc_tokens_list:
        for tok in set(d):
            df[tok] += 1
    scores = []
    for d in doc_tokens_list:
        tf = Counter(d)
        dl = len(d)
        s = 0.0
        for q in query_tokens:
            if q not in tf:
                continue
            idf = math.log(1.0 + (n_docs - df[q] + 0.5) / (df[q] + 0.5))
            denom = tf[q] + k1 * (1.0 - b + b * dl / max(avg_dl, 1e-9))
            s += idf * (tf[q] * (k1 + 1.0)) / max(denom, 1e-9)
        scores.append(s)
    return scores


def _load_domain_chunks(domain: str) -> list[dict[str, Any]]:
    subdir = _DOMAIN_DIRS.get(domain, "")
    if not subdir:
        return []
    folder = _KB_ROOT / subdir
    if not folder.exists():
        return []

    chunks: list[dict[str, Any]] = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".txt", ".md"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for idx, ch in enumerate(_chunk_text(text), start=1):
            chunks.append({
                "source_file": path.name,
                "domain": domain,
                "chunk_index": idx,
                "text": ch,
            })
    return chunks


def list_kb_documents(domain: str | None = None) -> list[dict[str, Any]]:
    targets = [domain] if domain else list(_DOMAIN_DIRS.keys())
    seen = set()
    docs = []
    for d in targets:
        sub = _DOMAIN_DIRS.get(d)
        if not sub or sub in seen:
            continue
        seen.add(sub)
        folder = _KB_ROOT / sub
        if not folder.exists():
            continue
        for p in sorted(folder.glob("*")):
            if p.is_file() and p.suffix.lower() in (".txt", ".md", ".pdf", ".docx"):
                docs.append({
                    "domain": d,
                    "filename": p.name,
                    "size_bytes": p.stat().st_size,
                    "status": "indexed" if p.suffix.lower() in (".txt", ".md") else "stored_needs_text_index",
                })
    return docs


def save_kb_document(domain: str, filename: str, content: str) -> dict[str, Any]:
    subdir = _DOMAIN_DIRS.get(domain)
    if not subdir:
        return {"ok": False, "error": f"Unknown domain: {domain}"}
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)
    if not safe_name.lower().endswith((".md", ".txt")):
        safe_name += ".md"
    folder = _KB_ROOT / subdir
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / safe_name
    out.write_text(content, encoding="utf-8")
    return {"ok": True, "domain": domain, "filename": safe_name, "bytes": out.stat().st_size}


def query_rag(domain: str, query: str, top_k: int = 3) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not query.strip():
        return {"domain": domain, "found": False, "answer": "Query is empty.", "sources": [], "duration_ms": 0}

    chunks = _load_domain_chunks(domain)
    if not chunks:
        return {
            "domain": domain,
            "found": False,
            "answer": f"No approved knowledge documents are currently indexed for domain '{domain}'.",
            "sources": [],
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }

    corpus = [c["text"] for c in chunks]
    # 1. TF-IDF cosine similarity
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(corpus + [query])
    tfidf_sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()

    # 2. Pure-Python BM25 lexical scoring
    q_toks = _tokenize(query)
    doc_toks = [_tokenize(t) for t in corpus]
    bm25_scores = _bm25_scores(q_toks, doc_toks)

    # 3. Reciprocal Rank Fusion (RRF)
    tfidf_ranks = {i: r for r, i in enumerate(tfidf_sims.argsort()[::-1])}
    bm25_ranks = {i: r for r, i in enumerate(sorted(range(len(bm25_scores)), key=lambda x: bm25_scores[x], reverse=True))}
    rrf_k = 60.0

    scored = []
    for i in range(len(chunks)):
        t_score = float(tfidf_sims[i])
        b_score = float(bm25_scores[i])
        # Strict relevance gate: must have real lexical or cosine match
        if t_score < 0.05 and b_score < 0.4:
            continue
        rrf = 1.0 / (rrf_k + tfidf_ranks[i] + 1) + 1.0 / (rrf_k + bm25_ranks[i] + 1)
        scored.append((rrf, t_score, b_score, i))

    scored.sort(key=lambda x: x[0], reverse=True)
    sources = []
    for rrf, t_score, b_score, i in scored[:top_k]:
        sources.append({
            "source_file": chunks[i]["source_file"],
            "domain": domain,
            "chunk_index": chunks[i]["chunk_index"],
            "similarity_score": round(t_score, 4),
            "bm25_score": round(b_score, 4),
            "hybrid_rrf_score": round(rrf, 5),
            "excerpt": chunks[i]["text"],
        })

    if not sources:
        return {
            "domain": domain,
            "found": False,
            "method": "hybrid_bm25_tfidf_rrf (domain-isolated)",
            "answer": f"No relevant section found in the '{domain}' knowledge base. Refusing to fabricate an answer or citation.",
            "sources": [],
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }

    best = sources[0]
    return {
        "domain": domain,
        "found": True,
        "method": "hybrid_bm25_tfidf_rrf (domain-isolated)",
        "answer": f"Retrieved from {best['source_file']} (chunk #{best['chunk_index']}, TF-IDF {best['similarity_score']}, BM25 {best['bm25_score']}): {best['excerpt']}",
        "sources": sources,
        "guardrail": "Grounded strictly in approved domain documents. Does not replace professional judgement.",
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
