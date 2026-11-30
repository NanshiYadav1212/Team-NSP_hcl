"""R1: comparison chart built only from values verified on the annual report pages."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

METRICS_CSV = Path(__file__).parent / "metrics.csv"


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
