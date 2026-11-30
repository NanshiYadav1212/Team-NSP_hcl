"""R1: comparison chart built only from values verified on the annual report pages."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import pymupdf
import streamlit as st

from chart.verify_metrics import verify

METRICS_CSV = Path(__file__).parent / "metrics.csv"
ROOT = Path(__file__).resolve().parent.parent


def load_metrics():
    df = pd.read_csv(METRICS_CSV)
    df = df[df["verified"] == "yes"].copy()          # chart never shows unverified values
    df["source"] = df["report"] + ", p. " + df["page"].astype(str)
    return df


def show_chart():
    df = load_metrics()

    fy26 = df[df["fiscal_year"] == "FY2025-26"]
    fig = px.bar(fy26, x="company", y="value", text="value",
                 hover_data={"source": True, "section": True, "basis": True, "value": ":,"},
                 title="Revenue from operations, FY2025-26 (consolidated)")
    fig.update_traces(texttemplate="₹%{y:,} cr", textposition="outside")
    fig.update_layout(yaxis_title="INR crore", xaxis_title="")
    st.plotly_chart(fig, width="stretch")

    fig2 = px.bar(df, x="company", y="value", color="fiscal_year", barmode="group",
                  hover_data={"source": True, "value": ":,"},
                  title="Revenue from operations: FY2024-25 vs FY2025-26")
    fig2.update_layout(yaxis_title="INR crore", xaxis_title="", legend_title="")
    st.plotly_chart(fig2, width="stretch")

    st.caption("All values: consolidated revenue from operations, INR crore, Ind AS, "
               "taken from each company's Consolidated Statement of Profit and Loss "
               "in its FY2025-26 annual report. Page = PDF page number. "
               "Every value was checked on the PDF page before use.")
    st.dataframe(df[["company", "fiscal_year", "value", "unit", "basis", "report", "page"]],
                 hide_index=True)


def _indian(n):
    """267021 -> '2,67,021' (Indian digit grouping used in some reports)."""
    s = str(n)
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def show_evidence():
    """Show the cited PDF page with the chart value highlighted, plus the automatic check."""
    df = load_metrics()
    st.subheader("Evidence for each chart value")

    c1, c2 = st.columns(2)
    company = c1.selectbox("Company", df["company"].unique())
    year = c2.selectbox("Fiscal year", df["fiscal_year"].unique())
    row = df[(df["company"] == company) & (df["fiscal_year"] == year)].iloc[0]

    checks, found = verify(row)
    if all(checks.values()):
        st.success(f"Verified: INR {int(row['value']):,} crore found on {row['report']}, "
                   f"page {row['page']}, in the {year} column of the {row['section']}.")
    else:
        st.error(f"Check failed: {checks}. Value read from the page: {found}")

    page = pymupdf.open(ROOT / "data" / "raw" / row["report"])[int(row["page"]) - 1]
    value = int(row["value"])
    for text in {f"{value:,}", _indian(value)}:
        for rect in page.search_for(text):
            page.add_highlight_annot(rect)
    st.image(page.get_pixmap(dpi=110).tobytes("png"),
             caption=f"{row['report']}, page {row['page']} (value highlighted)")
