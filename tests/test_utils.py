"""Tests for export, statistics, and environment helpers."""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from utils import (
    create_summary_dataframe,
    estimate_processing_time,
    export_summary_to_text,
    get_api_key,
)

SAMPLE_SUMMARY = {
    "total_chunks": 2,
    "summary_type": "bullet_points",
    "combined_summary": "Combined result.",
    "individual_summaries": [
        {
            "chunk_number": 1,
            "summary": "First result.",
            "ok": True,
            "original_length": 100,
            "summary_length": 20,
        },
        {
            "chunk_number": 2,
            "summary": "Error processing chunk: failure",
            "ok": False,
            "original_length": 200,
            "summary_length": 0,
        },
    ],
}


class UtilsTests(unittest.TestCase):
    def test_export_summary_to_text(self) -> None:
        report = export_summary_to_text(SAMPLE_SUMMARY, "sample.pdf")
        self.assertIn("File: sample.pdf", report)
        self.assertIn("Summary Type: Bullet Points", report)
        self.assertIn("Combined result.", report)
        self.assertIn("Chunk 1:", report)
        self.assertIn("Chunk 2 (FAILED):", report)

    def test_create_summary_dataframe(self) -> None:
        dataframe = create_summary_dataframe(SAMPLE_SUMMARY)

        self.assertEqual(len(dataframe), 2)
        self.assertEqual(
            list(dataframe.columns),
            [
                "Chunk",
                "Original Length",
                "Summary Length",
                "Compression Ratio",
                "Status",
            ],
        )
        self.assertEqual(dataframe.loc[0, "Compression Ratio"], 0.2)
        self.assertEqual(dataframe.loc[0, "Status"], "Success")
        self.assertEqual(dataframe.loc[1, "Status"], "Error")

    def test_create_summary_dataframe_empty(self) -> None:
        dataframe = create_summary_dataframe({"individual_summaries": []})
        self.assertTrue(dataframe.empty)
        self.assertIn("Compression Ratio", dataframe.columns)

    def test_estimate_processing_time(self) -> None:
        self.assertEqual(estimate_processing_time(0), "~5 seconds")
        self.assertEqual(estimate_processing_time(4), "~8 seconds")
        self.assertEqual(estimate_processing_time(100), "~1 min 20s")

    def test_get_api_key_strips_quotes(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": '"test-key-value"'}, clear=False):
            self.assertEqual(get_api_key(), "test-key-value")


if __name__ == "__main__":
    unittest.main()
