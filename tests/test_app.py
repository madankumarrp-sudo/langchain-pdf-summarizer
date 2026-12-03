"""Smoke tests for the Streamlit application."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from dotenv import load_dotenv
from streamlit.testing.v1 import AppTest

load_dotenv()

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class AppSmokeTests(unittest.TestCase):
    def test_app_renders_without_exceptions(self) -> None:
        if not os.getenv("GEMINI_API_KEY"):
            self.skipTest("GEMINI_API_KEY is required for the Streamlit app smoke test")

        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)

        self.assertFalse(app.exception)
        self.assertTrue(app.title)
        self.assertEqual(len(app.file_uploader), 1)
        self.assertEqual(len(app.sidebar.selectbox), 2)
        self.assertIn("Model", [item.label for item in app.sidebar.selectbox])
        self.assertIn("Summary Type", [item.label for item in app.sidebar.selectbox])


if __name__ == "__main__":
    unittest.main()
