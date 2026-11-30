"""FastAPI backend for the annual report comparator.

Endpoints
  GET  /            simple search-box page (HTML) that calls /ask
  GET  /health      is the service up, how many chunks are indexed
  POST /ask         R2: answer from the reports with citations, or "Not found"
  GET  /search      raw retrieval: top-k chunks with company, page and score
  GET  /metrics     R1: verified chart values with their source page

Run:  uvicorn api.main:app --reload      then open http://127.0.0.1:8000
API docs (auto-generated):              http://127.0.0.1:8000/docs
"""
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from qa.answer import ask
from qa.retrieve import search

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="IT Annual Report Comparator API", version="1.0",
              description="Answers questions only from the FY2025-26 annual reports "
                          "of TCS, Infosys and HCLTech, with page citations.")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500,
                          examples=["What was TCS's consolidated revenue from operations in FY2026?"])


class Citation(BaseModel):
    company: str
    report: str
    page: int
    score: float
    text: str


class AskResponse(BaseModel):
    status: str                    # "answered" or "not_found"
    answer: str
    citations: list[Citation]
    mode: str | None = None        # "llm" or "extractive"
    reason: str | None = None      # why it was refused


@app.get("/health")
def health():
    chunks = sum(1 for _ in open(ROOT / "data" / "chunks.jsonl", encoding="utf-8"))
    return {"status": "ok", "chunks": chunks}


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest):
    return ask(req.question.strip())


@app.get("/search")
def search_endpoint(q: str = Query(..., min_length=3, description="Search text"),
                    k: int = Query(5, ge=1, le=10, description="Number of chunks")):
    return [{"company": h["company"], "report": h["report"], "page": h["page"],
             "score": h["score"], "text": h["text"]} for h in search(q, k=k)]


@app.get("/metrics")
def metrics(fiscal_year: str | None = None):
    df = pd.read_csv(ROOT / "chart" / "metrics.csv")
    df = df[df["verified"] == "yes"]
    if fiscal_year:
        df = df[df["fiscal_year"] == fiscal_year]
    return df.to_dict(orient="records")


PAGE = """<!doctype html><html><head><meta charset="utf-8">
<title>Annual Report Q&A</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 16px;color:#222}
 form{display:flex;gap:8px} input{flex:1;padding:10px;font-size:16px}
 button{padding:10px 18px;font-size:16px;cursor:pointer}
 .ans{margin-top:20px;padding:14px;border-radius:8px}
 .ok{background:#e9f7ef;border:1px solid #9fd8b4} .nf{background:#fff7e0;border:1px solid #f0d58a}
 .src{margin-top:10px;font-size:14px} details{margin:6px 0} .muted{color:#666;font-size:13px}
</style></head><body>
<h2>Ask the annual reports</h2>
<p class="muted">TCS, Infosys and HCLTech, FY2025-26. Answers come only from the reports, with page citations.</p>
<form id="f"><input id="q" placeholder="e.g. What was TCS's consolidated revenue in FY2026?" required minlength="3">
<button>Ask</button></form>
<div id="out"></div>
<script>
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
document.getElementById('f').onsubmit=async e=>{
  e.preventDefault(); const out=document.getElementById('out'); out.innerHTML='<p class="muted">Searching...</p>';
  try{
    const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question:document.getElementById('q').value})});
    const d=await r.json();
    if(!r.ok){out.innerHTML='<div class="ans nf">'+esc(JSON.stringify(d.detail))+'</div>';return;}
    let h='<div class="ans '+(d.status==='answered'?'ok':'nf')+'">'+esc(d.answer);
    if(d.reason) h+='<div class="muted">Why: '+esc(d.reason)+'</div>';
    h+='</div>';
    if(d.citations.length){h+='<div class="src"><b>Sources</b>';
      for(const c of d.citations) h+='<details><summary>'+esc(c.company)+', '+esc(c.report)+', page '+c.page+
        ' (match '+c.score+')</summary><p>'+esc(c.text)+'</p></details>';
      h+='</div>';}
    out.innerHTML=h;
  }catch(err){out.innerHTML='<div class="ans nf">Error: '+esc(err)+'</div>';}
};
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE
