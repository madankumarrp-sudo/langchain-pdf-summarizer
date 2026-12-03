"""Shared UI and validation helpers for the Streamlit app."""

from __future__ import annotations

import os

import streamlit as st


def get_api_key() -> str:
    """Return the Gemini API key from the environment without printing it."""
    return os.getenv("GEMINI_API_KEY", "").strip().strip("'\"")


def validate_api_key() -> bool:
    """Check that a usable-looking Gemini API key is configured."""
    api_key = get_api_key()

    if not api_key:
        st.error(
            "GEMINI_API_KEY not found. Copy `.env.example` to `.env`, add your key, "
            "and restart the app."
        )
        st.info("Get a free key at https://aistudio.google.com/apikey")
        return False

    if api_key == "your_gemini_api_key_here":
        st.error("GEMINI_API_KEY is still the placeholder value. Add a real key to `.env`.")
        st.info("Get a free key at https://aistudio.google.com/apikey")
        return False

    if len(api_key) < 20:
        st.error("GEMINI_API_KEY seems incomplete. Add a valid key to `.env`.")
        st.info("Get a free key at https://aistudio.google.com/apikey")
        return False

    st.sidebar.caption("🔑 Gemini API key loaded")
    return True
