"""R2 step 2: answer a question only from the annual reports, with citations.

Refusal happens in three places:
  1. retrieval score too low            -> "Not found in the reports" (no LLM call)
  2. the LLM replies NOT_FOUND           -> "Not found in the reports"
  3. a number in the answer is not in the cited excerpts -> answer rejected
If no LLM key is configured, an extractive answer (the best matching sentence) is returned.
"""
import os
import re

from qa.retrieve import companies_in, content_words, search, weighted_overlap

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

NOT_FOUND = "Not found in the reports."
MIN_SCORE = 0.40     # below this, the best excerpt is too unrelated to answer from

# The brief puts these out of scope: share-price prediction and investment advice.
OUT_OF_SCOPE = [r"share price", r"stock price", r"target price", r"\bpredict", r"\bforecast",
                r"should i (buy|sell|invest)", r"investment advice", r"\bbuy (the )?shares?"]
# Listed IT companies whose reports we did NOT ingest.
OTHER_COMPANIES = ["wipro", "tech mahindra", "ltimindtree", "lti mindtree", "mphasis", "persistent",
                   "coforge", "cognizant", "accenture", "capgemini", "hexaware", "zensar", "birlasoft"]
TOP_K = 8            # excerpts passed to the model

PROMPT = """You answer questions about the FY2025-26 annual reports of TCS, Infosys and HCLTech.
Use ONLY the numbered excerpts below. Do not use outside knowledge.
After every fact, cite the excerpt number in square brackets, e.g. [2].
Keep the answer short (1-3 sentences) and copy numbers exactly as written.
If the excerpts do not contain the answer, reply with exactly: NOT_FOUND

Excerpts:
{excerpts}

Question: {question}
Answer:"""


def _llm(prompt):
    """Call any OpenAI-compatible API (OpenAI, Groq, Gemini) configured in .env."""
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=os.getenv("LLM_BASE_URL") or None)
    r = client.chat.completions.create(
        model=os.environ["LLM_MODEL"], temperature=0,
        messages=[{"role": "user", "content": prompt}])
    return r.choices[0].message.content.strip()


def _digits(text):
    return re.sub(r"[,\s]", "", text)


def numbers_supported(answer, excerpts):
    """Every number of 3+ digits in the answer must appear in the cited excerpts."""
    source = _digits(" ".join(excerpts))
    answer = re.sub(r"\[\d+\]", "", answer)                      # drop citation markers
    nums = [_digits(n) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", answer)]
    is_year = re.compile(r"^(19|20)\d\d$")                          # FY2026 etc. are not data
    return all(n in source for n in nums
               if len(n.replace(".", "")) >= 3 and not is_year.match(n))


def _cite(hit):
    return {"company": hit["company"], "report": hit["report"], "page": hit["page"],
            "score": hit["score"], "text": hit["text"]}


def _extractive(question, hits, window=35):
    """No LLM: return the 35-word window of the top excerpts that best matches the question.

    Report text has few full stops (tables, headings), so we slide a word window
    instead of splitting into sentences. Windows that contain a number get a small
    bonus, because most questions here ask for a figure.
    """
    q_words = content_words(question)
    best_score, best_text, best_hit = -1, "", hits[0]
    for hit in hits[:3]:
        words = hit["text"].split()
        for i in range(0, max(len(words) - window, 0) + 1, 5):
            chunk = words[i:i + window]
            w = content_words(" ".join(chunk))
            score = 3 * weighted_overlap(q_words, w) + (0.5 if re.search(r"\d[\d,.]{1,}", " ".join(chunk)) else 0)
            score += hit["score"]          # prefer the better-ranked excerpt on ties
            if score > best_score:
                best_score, best_text, best_hit = score, " ".join(chunk), hit
    return {"status": "answered", "mode": "extractive",
            "answer": f'"...{best_text}..."', "citations": [_cite(best_hit)]}


def _refuse(reason):
    return {"status": "not_found", "answer": NOT_FOUND, "citations": [], "reason": reason}


def ask(question):
    q = question.lower()
    if any(re.search(p, q) for p in OUT_OF_SCOPE):
        return _refuse("out of scope: the reports do not contain share-price predictions or investment advice")
    if not companies_in(question) and any(c in q for c in OTHER_COMPANIES):
        return _refuse("the question is about a company whose report is not in our sources")

    hits = search(question, k=TOP_K)
    best = max((h["score"] for h in hits), default=0)
    if best < MIN_SCORE:
        return _refuse(f"best match score {best} < {MIN_SCORE}")

    if not os.getenv("LLM_API_KEY"):
        return _extractive(question, hits)

    excerpts = "\n\n".join(f"[{i}] {h['company']}, {h['report']}, page {h['page']}:\n{h['text']}"
                           for i, h in enumerate(hits, 1))
    try:
        reply = _llm(PROMPT.format(excerpts=excerpts, question=question))
    except Exception as e:                       # bad key/model, rate limit, no internet
        r = _extractive(question, hits)
        r["reason"] = f"LLM unavailable ({type(e).__name__}); showing the matching passage instead"
        return r
    raw = reply
    # Models write citations in different styles: [1], 【1】, (1), [Excerpt 1], (excerpt 1)
    reply = re.sub(r"[\[【(]\s*(?:excerpt\s*)?(\d{1,2})\s*(?:†[^\]】)]*)?[\]】)]", r"[\1]", reply, flags=re.I)
    if reply.strip().upper().startswith("NOT_FOUND") or reply.strip().upper() == "NOT_FOUND":
        r = _refuse("the model found no answer in the excerpts"); r["raw"] = raw; return r

    used = sorted({int(n) for n in re.findall(r"\[(\d+)\]", reply) if 1 <= int(n) <= len(hits)})
    if not used:
        # No markers: cite the excerpts that contain every number the answer states.
        nums = [n for n in re.findall(r"\d[\d,]*(?:\.\d+)?", reply) if len(_digits(n).replace(".", "")) >= 3]
        used = [i for i, h in enumerate(hits, 1) if nums and numbers_supported(reply, [h["text"]])]
    if not used:
        r = _refuse("the model's answer could not be tied to an excerpt"); r["raw"] = raw; return r
    cited = [hits[n - 1] for n in used]
    if not numbers_supported(reply, [h["text"] for h in cited]):
        r = _refuse("a number in the model's answer is not in the cited excerpts"); r["raw"] = raw; return r
    if not re.search(r"\[\d+\]", reply):
        reply += " " + " ".join(f"[{n}]" for n in used)

    answer = re.sub(r"\[(\d+)\]", lambda m: f"[{hits[int(m.group(1)) - 1]['company']}, "
                    f"p.{hits[int(m.group(1)) - 1]['page']}]" if 1 <= int(m.group(1)) <= len(hits)
                    else "", reply)
    return {"status": "answered", "mode": "llm", "answer": answer,
            "citations": [_cite(h) for h in cited], "raw": raw}


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "What was TCS revenue from operations in FY2026?"
    r = ask(q)
    print(r["status"], "|", r["answer"])
    for c in r["citations"]:
        print(f"  - {c['company']}, {c['report']}, page {c['page']} (score {c['score']})")
    if r.get("reason"):
        print("  reason:", r["reason"])
