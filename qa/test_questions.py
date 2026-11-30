"""R2 step 4: run fixed questions and report how many behave as expected.

Run:  python -m qa.test_questions      (results also saved to qa/last_test_run.txt)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lets "Run file" work too
from qa.answer import ask  # noqa: E402
from qa.retrieve import search  # noqa: E402

# (question, expected status, expected company)
CASES = [
    ("What was TCS's consolidated revenue from operations in FY2026?", "answered", "TCS"),
    ("How many employees does Infosys have?", "answered", "Infosys"),
    ("What is HCLTech's attrition rate?", "answered", "HCLTech"),
    ("What is Infosys's total revenue in fiscal 2026?", "answered", "Infosys"),
    ("How many employees does TCS have?", "answered", "TCS"),
    ("What will TCS's share price be next year?", "not_found", None),
    ("Who won the IPL in 2025?", "not_found", None),
    ("What is Wipro's revenue?", "not_found", None),
]

lines, ok = [], 0
for q, status, company in CASES:
    hits = search(q, k=5)
    r = ask(q)
    cited = r["citations"][0] if r["citations"] else {}
    good = r["status"] == status and (company is None or cited.get("company") == company)
    ok += good
    src = f"{cited.get('company')} p.{cited.get('page')}" if cited else "-"
    lines.append(f"{'PASS' if good else 'FAIL'} | {r['status']:9} | {src:14} | {q}")
    lines.append(f"       top hits: " + ", ".join(f"{h['company']} p.{h['page']} ({h['score']})" for h in hits))
    lines.append(f"       answer: {r['answer'][:160]}")
    if r.get("raw"):
        lines.append(f"       raw model reply: {r['raw'][:220]!r}")
    if r.get("reason"):
        lines.append(f"       reason: {r['reason']}")
lines.append(f"\n{ok}/{len(CASES)} questions behaved as expected.")
out = "\n".join(lines)
print(out)
(Path(__file__).parent / "last_test_run.txt").write_text(out, encoding="utf-8")
