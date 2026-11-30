"""R2 step 1: index the page-level chunks in ChromaDB and search them.

If the question names a company, only that company's report is searched,
so an answer about TCS can never cite an Infosys page.
"""
import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent.parent
CHUNKS = ROOT / "data" / "chunks.jsonl"
DB_DIR = ROOT / "chroma_db"
MODEL_NAME = "all-MiniLM-L6-v2"   # small, fast, runs on a laptop CPU

COMPANY_ALIASES = {
    "TCS": ["tcs", "tata consultancy"],
    "Infosys": ["infosys", "infy"],
    "HCLTech": ["hcltech", "hcl tech", "hcl technologies", "hcl"],
}

_model = None
_col = None


def _collection():
    """Open (or build once) the persistent ChromaDB collection."""
    global _model, _col
    if _col is None:
        _model = SentenceTransformer(MODEL_NAME)
        client = chromadb.PersistentClient(path=str(DB_DIR))
        _col = client.get_or_create_collection("reports", metadata={"hnsw:space": "cosine"})
        if _col.count() == 0:
            _build_index(_col)
    return _col


def _build_index(col):
    chunks = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
    for i in range(0, len(chunks), 256):
        batch = chunks[i:i + 256]
        col.add(
            ids=[f"{c['company']}_{c['page']}_{i + j}" for j, c in enumerate(batch)],
            documents=[c["text"] for c in batch],
            embeddings=_model.encode([c["text"] for c in batch]).tolist(),
            metadatas=[{"company": c["company"], "page": c["page"], "report": c["report"]}
                       for c in batch],
        )
    print(f"Indexed {col.count()} chunks")


def companies_in(question):
    q = question.lower()
    return [name for name, aliases in COMPANY_ALIASES.items() if any(a in q for a in aliases)]


STOPWORDS = {"what", "which", "does", "have", "many", "much", "their", "this", "that", "with",
             "from", "year", "years", "company", "report", "annual", "about", "were", "will", "there"}


def content_words(text):
    """Lower-case words of 4+ letters, minus filler words, with a plural 's' removed."""
    import re
    words = re.findall(r"[a-z]{4,}", text.lower())
    return {w.rstrip("s") for w in words if w not in STOPWORDS}


_kw = None   # keyword index: (chunks, their content words, idf)


def _keyword_index():
    global _kw
    if _kw is None:
        import math
        chunks = [json.loads(l) for l in open(CHUNKS, encoding="utf-8")]
        words = [content_words(c["text"]) for c in chunks]
        df = {}
        for ws in words:
            for w in ws:
                df[w] = df.get(w, 0) + 1
        idf = {w: math.log(len(chunks) / n) for w, n in df.items()}
        _kw = (chunks, words, idf)
    return _kw


def weighted_overlap(q_words, text_words):
    """Share of the question's (IDF-weighted) words found in the text: rare words count more."""
    _, _, idf = _keyword_index()
    total = sum(idf.get(w, 0) for w in q_words) or 1
    return sum(idf.get(w, 0) for w in q_words & text_words) / total


NUMBER = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?%?|\d+(?:\.\d+)?%"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_reranker = "unloaded"


def proximity(q_words, text, span=4):
    """How strongly a question keyword sits right next to a figure ("3,28,594 Employees").

    Factual questions here almost always ask for a number, so a chunk where the keyword
    is within `span` words of a number is far more likely to hold the answer than a chunk
    that only mentions the keyword. Returns 0..1 (IDF of the best such keyword, normalised).
    """
    import re
    _, _, idf = _keyword_index()
    top = max((idf.get(w, 0) for w in q_words), default=0) or 1
    toks = text.split()
    best = 0.0
    for i, t in enumerate(toks):
        w = re.sub(r"[^a-z]", "", t.lower()).rstrip("s")
        if w in q_words:
            window = toks[max(0, i - span): i + span + 1]
            if any(re.fullmatch(NUMBER, x.strip(".,;:()")) for x in window):
                best = max(best, idf.get(w, 0))
    return best / top


def _get_reranker():
    """Cross-encoder that reads (question, passage) together. None if it cannot load."""
    global _reranker
    if _reranker == "unloaded":
        try:
            from sentence_transformers import CrossEncoder
            _reranker = CrossEncoder(RERANK_MODEL)
        except Exception as e:                      # no internet / model missing
            print(f"Reranker unavailable ({type(e).__name__}); using simple re-ranking")
            _reranker = None
    return _reranker


def search(question, k=5, candidates=20):
    """Hybrid search + re-ranking. Returns the top-k chunks for each company named.

    1. Candidates per company from two sources:
       - semantic search (embeddings), and
       - keyword search: IDF-weighted word overlap + a bonus when a keyword sits next to a number.
    2. Re-rank the merged pool with a cross-encoder (falls back to semantic + keyword score).
    `score` stays the pure semantic score; the not-found threshold uses it.
    """
    import math
    import numpy as np
    col = _collection()
    q_emb = _model.encode([question], normalize_embeddings=True)[0]
    targets = companies_in(question) or [None]
    q_words = content_words(question)
    chunks, words, _ = _keyword_index()
    reranker = _get_reranker()
    results = []
    for company in targets:
        pool = {}
        r = col.query(query_embeddings=[q_emb.tolist()], n_results=candidates,
                      where={"company": company} if company else None)
        for d, m, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
            pool[(m["company"], m["page"], d[:80])] = {"text": d, **m, "score": round(1 - dist, 3)}
        kw = sorted(((weighted_overlap(q_words, ws) + 0.5 * proximity(q_words, chunks[i]["text"]), i)
                     for i, ws in enumerate(words)
                     if company is None or chunks[i]["company"] == company), reverse=True)[:candidates]
        new = [chunks[i] for sc, i in kw if sc > 0
               and (chunks[i]["company"], chunks[i]["page"], chunks[i]["text"][:80]) not in pool]
        if new:
            embs = _model.encode([c["text"] for c in new], normalize_embeddings=True)
            for c, e in zip(new, embs):
                pool[(c["company"], c["page"], c["text"][:80])] = {
                    "text": c["text"], "company": c["company"], "report": c["report"],
                    "page": c["page"], "score": round(float(np.dot(q_emb, e)), 3)}
        hits = list(pool.values())
        for h in hits:
            h["keyword"] = round(weighted_overlap(q_words, content_words(h["text"]))
                                 + 0.5 * proximity(q_words, h["text"]), 3)
        if reranker is not None:
            ce = reranker.predict([(question, h["text"]) for h in hits])
            for h, c in zip(hits, ce):
                h["rank_score"] = round(1 / (1 + math.exp(-float(c))) + 0.3 * h["keyword"], 3)
        else:
            for h in hits:
                h["rank_score"] = round(h["score"] + 0.5 * h["keyword"], 3)
        results += sorted(hits, key=lambda h: -h["rank_score"])[:k]
    return sorted(results, key=lambda h: -h["rank_score"])


if __name__ == "__main__":
    for q in ["What was TCS revenue from operations?", "What is HCLTech's attrition rate?"]:
        print("\nQ:", q)
        for h in search(q, k=3):
            print(f"  {h['company']} p.{h['page']} score={h['score']} | {h['text'][:90]}")
