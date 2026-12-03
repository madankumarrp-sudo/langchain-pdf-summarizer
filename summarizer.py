"""LangChain and Gemini summarization pipeline."""

from __future__ import annotations

import os
import re
from typing import Any

from dotenv import load_dotenv
from langchain_core.runnables import RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI

from prompts import ANALYSIS, CHUNK_SUMMARY, COMBINE, QUOTES, STYLES

load_dotenv()

DEFAULT_MODEL = "gemini-3.1-flash-lite"


def _message_text(message: Any) -> str:
    """Extract text from Gemini 2.x/3.x AIMessage content shapes."""
    text = getattr(message, "text", None)
    if isinstance(text, str):
        return text.strip()

    content = getattr(message, "content", message)
    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                block_text = block.get("text")
                if isinstance(block_text, str):
                    parts.append(block_text)
            else:
                block_text = getattr(block, "text", None)
                if isinstance(block_text, str):
                    parts.append(block_text)
        return "".join(parts).strip()

    return str(content).strip()


class PDFSummarizer:
    """Run map-reduce summarization and optional analysis with Gemini."""

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        temperature: float = 0.3,
        max_retries: int = 3,
        max_concurrency: int = 4,
    ) -> None:
        api_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip().strip("'\"")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. Add a valid key to .env before creating the summarizer."
            )

        self.model = model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
        self.max_concurrency = max_concurrency
        self.llm = ChatGoogleGenerativeAI(
            model=self.model,
            temperature=temperature,
            api_key=api_key,
            max_retries=max_retries,
        )

        parser = RunnableLambda(_message_text)
        self.chunk_chain = CHUNK_SUMMARY | self.llm | parser
        self.combine_chain = COMBINE | self.llm | parser
        self.analysis_chain = ANALYSIS | self.llm | parser
        self.quotes_chain = QUOTES | self.llm | parser

    def summarize_text(self, text: str, summary_type: str = "detailed") -> str:
        """Summarize one piece of text in the requested style."""
        style = STYLES.get(summary_type, STYLES["detailed"])
        return self.chunk_chain.invoke({"style": style, "text": text})

    def summarize_chunks(self, chunks: list[str], summary_type: str = "detailed") -> dict:
        """Summarize chunks concurrently, then combine successful summaries."""
        style = STYLES.get(summary_type, STYLES["detailed"])
        inputs = [{"style": style, "text": chunk} for chunk in chunks]

        if not inputs:
            return {
                "individual_summaries": [],
                "combined_summary": "No text chunks were provided.",
                "total_chunks": 0,
                "summary_type": summary_type,
            }

        try:
            results = self.chunk_chain.batch(
                inputs,
                config={"max_concurrency": self.max_concurrency},
                return_exceptions=True,
            )
        except Exception as exc:  # noqa: BLE001 - surface the failure per chunk
            results = [exc] * len(inputs)

        summaries = []
        for chunk_number, (chunk, result) in enumerate(zip(chunks, results), start=1):
            ok = not isinstance(result, Exception)
            summary = str(result) if ok else f"Error processing chunk: {result}"
            summaries.append(
                {
                    "chunk_number": chunk_number,
                    "summary": summary,
                    "ok": ok,
                    "original_length": len(chunk),
                    "summary_length": len(summary) if ok else 0,
                }
            )

        return {
            "individual_summaries": summaries,
            "combined_summary": self.combine_summaries(summaries, summary_type),
            "total_chunks": len(chunks),
            "summary_type": summary_type,
        }

    def combine_summaries(
        self, chunk_summaries: list[dict], summary_type: str
    ) -> str:
        """Merge successful chunk summaries, falling back safely on failure."""
        valid = [item["summary"] for item in chunk_summaries if item.get("ok")]
        if not valid:
            return "No valid summaries were generated."
        if len(valid) == 1:
            return valid[0]

        sections = "\n\n".join(
            f"Section {index}: {summary}"
            for index, summary in enumerate(valid, start=1)
        )
        style = STYLES.get(summary_type, STYLES["detailed"])

        try:
            return self.combine_chain.invoke({"style": style, "summaries": sections})
        except Exception:  # noqa: BLE001 - return the section summaries instead
            return f"Combined Summary:\n\n{sections}"

    def analyze_document_structure(self, text: str) -> dict:
        """Return a short document-structure analysis, or an error status."""
        try:
            analysis = self.analysis_chain.invoke({"text": text[:3000]})
            return {"analysis": analysis, "status": "success"}
        except Exception as exc:  # noqa: BLE001 - analysis is optional
            return {"analysis": f"Error analyzing document: {exc}", "status": "error"}

    def extract_key_quotes(self, text: str) -> list[str]:
        """Extract up to ten clean quote lines from the model response."""
        response = self.quotes_chain.invoke({"text": text})
        lines = []
        for line in response.splitlines():
            cleaned = re.sub(r"^\s*(?:\d+[.)]|[-*•])\s*", "", line)
            cleaned = cleaned.strip().strip(' "\u201c\u201d')
            if cleaned:
                lines.append(cleaned)
        return lines[:10]
