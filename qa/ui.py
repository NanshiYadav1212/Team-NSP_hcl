"""R2 step 3: the question box shown in app.py."""
import streamlit as st

from qa.answer import ask

EXAMPLES = [
    "What was TCS's consolidated revenue from operations in FY2026?",
    "How many employees does Infosys have?",
    "What is HCLTech's attrition rate?",
    "What will TCS's share price be next year?",
    "What is Wipro's revenue?",
]


def show_qa():
    st.caption("Answers come only from the three annual reports, with company and page for every fact.")
    with st.expander("Example questions"):
        for e in EXAMPLES:
            st.code(e, language=None)
    question = st.text_input("Ask a question about the reports")
    if not question:
        return
    with st.spinner("Searching the reports..."):
        r = ask(question)
    if r["status"] == "not_found":
        st.warning(r["answer"])
        st.caption(f"Why: {r.get('reason', '')}")
        return
    st.success(r["answer"])
    if r.get("mode") == "extractive":
        st.caption("Extractive mode (no LLM key set): showing the matching sentence from the report.")
    st.markdown("**Sources**")
    for c in r["citations"]:
        with st.expander(f"{c['company']}, {c['report']}, page {c['page']} (match {c['score']})"):
            st.write(c["text"])
