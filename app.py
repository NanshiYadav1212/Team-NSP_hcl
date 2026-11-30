import streamlit as st
from chart.make_chart import show_chart, show_evidence

st.set_page_config(page_title="IT Annual Report Comparator", layout="wide")
st.title("TCS vs Infosys vs HCLTech: FY2025-26 Annual Reports")

st.header("R1: Revenue comparison")
show_chart()
show_evidence()

st.header("R2: Ask the annual reports")
st.info("Question box coming in the next iteration.")
