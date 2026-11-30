"""Run R1 on its own:  streamlit run chart/demo_chart.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import streamlit as st
from chart.make_chart import show_chart

st.set_page_config(page_title="R1 - Revenue comparison", layout="centered")
show_chart()
