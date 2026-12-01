"""Deprecated Streamlit entry point.

The supported application is the React frontend plus FastAPI backend.
Use run_api.bat and run_ui.bat instead.
"""

import streamlit as st

st.set_page_config(
    page_title="LLM Hallucination Analysis",
    page_icon="A",
    layout="wide",
)
st.title("API-only React application")
st.info(
    "The Streamlit interface is deprecated. Start the FastAPI backend and React frontend "
    "to compare models through Gemini and OpenRouter APIs."
)
