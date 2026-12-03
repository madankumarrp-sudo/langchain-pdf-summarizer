"""Shared UI, export, and validation helpers for the Streamlit app."""

from __future__ import annotations

import os
import time

import pandas as pd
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


def format_summary_display(summary_data: dict) -> None:
    """Render final summary, metrics, and per-chunk summaries."""
    individual = summary_data.get("individual_summaries", [])
    successful = sum(1 for item in individual if item.get("ok"))
    total_chunks = int(summary_data.get("total_chunks", 0) or 0)
    summary_type = str(summary_data.get("summary_type", "detailed")).replace("_", " ").title()

    st.subheader("📊 Summary Statistics")
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Chunks", total_chunks)
    col2.metric("Successful Summaries", successful)
    col3.metric("Summary Type", summary_type)

    st.subheader("📝 Final Summary")
    st.write(summary_data.get("combined_summary") or "No summary available.")

    with st.expander("View Individual Chunk Summaries"):
        if not individual:
            st.info("No chunk summaries were generated.")
            return

        for item in individual:
            failed = not item.get("ok")
            heading = f"**Chunk {item.get('chunk_number', '?')}**"
            if failed:
                heading += " ⚠ failed"
            st.write(heading)
            st.write(item.get("summary", ""))
            st.caption(
                f"Original length: {item.get('original_length', 0):,} chars · "
                f"Summary length: {item.get('summary_length', 0):,} chars"
            )
            st.divider()


def export_summary_to_text(summary_data: dict, filename: str = "") -> str:
    """Build a downloadable plain-text report."""
    individual = summary_data.get("individual_summaries", [])
    summary_type = str(summary_data.get("summary_type", "detailed")).replace("_", " ").title()

    lines = ["PDF Summary Report", "==================", ""]
    if filename:
        lines.append(f"File: {filename}")
    lines += [
        f"Summary Type: {summary_type}",
        f"Total Chunks Processed: {summary_data.get('total_chunks', 0)}",
        f"Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "FINAL SUMMARY",
        "=============",
        "",
        str(summary_data.get("combined_summary", "")),
        "",
        "INDIVIDUAL CHUNK SUMMARIES",
        "==========================",
        "",
    ]

    for item in individual:
        status = "" if item.get("ok") else " (FAILED)"
        lines += [
            f"Chunk {item.get('chunk_number', '?')}{status}:",
            str(item.get("summary", "")),
            "",
        ]

    return "\n".join(lines)


def create_summary_dataframe(summary_data: dict) -> pd.DataFrame:
    """Build one statistics row per chunk."""
    rows = []
    for item in summary_data.get("individual_summaries", []):
        original_length = int(item.get("original_length", 0) or 0)
        summary_length = int(item.get("summary_length", 0) or 0)
        rows.append(
            {
                "Chunk": item.get("chunk_number", "?"),
                "Original Length": original_length,
                "Summary Length": summary_length,
                "Compression Ratio": (
                    round(summary_length / original_length, 2)
                    if original_length
                    else 0.0
                ),
                "Status": "Success" if item.get("ok") else "Error",
            }
        )

    columns = [
        "Chunk",
        "Original Length",
        "Summary Length",
        "Compression Ratio",
        "Status",
    ]
    return pd.DataFrame(rows, columns=columns)


def estimate_processing_time(num_chunks: int) -> str:
    """Estimate processing time assuming four concurrent chunk calls."""
    seconds = int(max(num_chunks, 0) * 3 / 4 + 5)
    if seconds < 60:
        return f"~{seconds} seconds"
    return f"~{seconds // 60} min {seconds % 60}s"
