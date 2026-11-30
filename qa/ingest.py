"""Step 1 of R2: read each annual report page by page and split it into chunks.

Every chunk keeps its company, report file and page number, so answers can cite
(company, report, page) later.
"""
import json
import os

import pymupdf as fitz

PDFS = {
    "TCS": "data/raw/tcs_ar_fy26.pdf",
    "Infosys": "data/raw/infosys_ar_fy26.pdf",
    "HCLTech": "data/raw/hcltech_ar_fy26.pdf",
}

CHUNK_WORDS = 250   # long enough to hold a full paragraph or a small table
OVERLAP = 50        # so a sentence cut at a chunk edge still appears whole once
MIN_CHARS = 100     # skip near-empty pages (covers, dividers)


def extract(company, path):
    doc = fitz.open(path)
    chunks = []
    for page_no, page in enumerate(doc, start=1):
        words = page.get_text().split()
        step = CHUNK_WORDS - OVERLAP
        for i in range(0, max(len(words), 1), step):
            text = " ".join(words[i:i + CHUNK_WORDS])
            if len(text) >= MIN_CHARS:
                chunks.append({
                    "company": company,
                    "report": os.path.basename(path),
                    "page": page_no,
                    "text": text,
                })
    return chunks, len(doc)


if __name__ == "__main__":
    all_chunks = []
    for company, path in PDFS.items():
        chunks, pages = extract(company, path)
        print(f"{company}: {pages} pages -> {len(chunks)} chunks")
        all_chunks += chunks
    os.makedirs("data", exist_ok=True)
    with open("data/chunks.jsonl", "w", encoding="utf-8") as f:
        for ch in all_chunks:
            f.write(json.dumps(ch, ensure_ascii=False) + "\n")
    print(f"Total: {len(all_chunks)} chunks written to data/chunks.jsonl")
