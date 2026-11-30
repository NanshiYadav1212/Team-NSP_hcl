import streamlit as st
from chart.make_chart import show_chart, show_evidence
from qa.ui import show_qa

st.set_page_config(page_title="IT Annual Report Comparator", layout="wide")
st.title("TCS vs Infosys vs HCLTech: FY2025-26 Annual Reports")

st.header("R1: Revenue comparison")
show_chart()
show_evidence()

st.header("R2: Ask the annual reports")
show_qa()
