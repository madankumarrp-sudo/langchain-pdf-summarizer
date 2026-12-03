"""Streamlit entry point for the LangChain PDF Summarizer."""

import os

import streamlit as st
from dotenv import load_dotenv

from utils import validate_api_key

load_dotenv()

MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
]

st.set_page_config(
    page_title="LangChain PDF Summarizer",
    page_icon="📄",
    layout="wide",
)


def main() -> None:
    st.title("📄 LangChain PDF Summarizer")
    st.caption("Upload a PDF and generate a structured summary with Google Gemini.")

    if not validate_api_key():
        st.stop()

    default_model = os.getenv("GEMINI_MODEL", MODELS[0])
    models = MODELS if default_model in MODELS else [default_model, *MODELS]

    st.sidebar.header("⚙ Settings")
    st.sidebar.selectbox(
        "Model",
        models,
        index=models.index(default_model),
        help="Gemini model used for all LLM calls",
    )

    st.info(
        "Phase 1 scaffold is running. PDF upload, extraction, and summarization "
        "will be added in Phases 2-4."
    )

    st.subheader("Build progress")
    st.progress(2 / 7, text="Phase 1 of 6 complete: project scaffold and dependencies")

    st.markdown(
        """
        **Next up**

        1. PDF metadata, text extraction, cleaning, and chunking.
        2. LangChain prompt templates and Gemini summarization chain.
        3. Streamlit upload flow, results, and downloads.
        4. Tests, hardening, and release.
        """
    )


if __name__ == "__main__":
    main()
