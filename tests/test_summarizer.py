"""Tests for prompt rendering and the summarization pipeline."""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from prompts import ANALYSIS, CHUNK_SUMMARY, COMBINE, QUOTES, STYLES
from summarizer import PDFSummarizer, _message_text


class FakeChain:
    def __init__(
        self,
        response: str | None = None,
        batch_responses: list | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response
        self.batch_responses = batch_responses
        self.error = error
        self.calls: list = []

    def invoke(self, inputs):
        self.calls.append(inputs)
        if self.error:
            raise self.error
        return self.response

    def batch(self, inputs, **kwargs):
        self.calls.append((inputs, kwargs))
        if self.error:
            raise self.error
        if self.batch_responses is not None:
            return self.batch_responses
        return [self.response] * len(inputs)


def make_summarizer(
    chunk_chain: FakeChain | None = None,
    combine_chain: FakeChain | None = None,
    analysis_chain: FakeChain | None = None,
    quotes_chain: FakeChain | None = None,
) -> PDFSummarizer:
    summarizer = PDFSummarizer.__new__(PDFSummarizer)
    summarizer.model = "test-model"
    summarizer.max_concurrency = 4
    summarizer.chunk_chain = chunk_chain or FakeChain("chunk summary")
    summarizer.combine_chain = combine_chain or FakeChain("combined summary")
    summarizer.analysis_chain = analysis_chain or FakeChain("analysis")
    summarizer.quotes_chain = quotes_chain or FakeChain("quote one\nquote two")
    return summarizer


class PromptTests(unittest.TestCase):
    def test_styles_cover_reference_options(self) -> None:
        self.assertEqual(
            set(STYLES),
            {"brief", "detailed", "bullet_points", "executive"},
        )

    def test_chunk_prompt_renders_style_and_text(self) -> None:
        messages = CHUNK_SUMMARY.format_messages(style="brief", text="Document body")
        rendered = "\n".join(str(message.content) for message in messages)
        self.assertIn("brief", rendered)
        self.assertIn("Document body", rendered)

    def test_combine_analysis_and_quotes_prompts_render(self) -> None:
        combine = COMBINE.format_messages(style="detailed", summaries="Section text")
        analysis = ANALYSIS.format_messages(text="Document body")
        quotes = QUOTES.format_messages(text="Document body")

        self.assertIn("Section text", str(combine[-1].content))
        self.assertIn("Document body", str(analysis[-1].content))
        self.assertIn("Document body", str(quotes[-1].content))


class MessageTextTests(unittest.TestCase):
    def test_reads_string_content(self) -> None:
        self.assertEqual(_message_text(SimpleNamespace(content="hello")), "hello")

    def test_reads_text_property(self) -> None:
        self.assertEqual(_message_text(SimpleNamespace(text="hello")), "hello")

    def test_joins_list_blocks(self) -> None:
        message = SimpleNamespace(
            content=[
                {"type": "text", "text": "Hello "},
                {"type": "text", "text": "world"},
            ]
        )
        self.assertEqual(_message_text(message), "Hello world")


class SummarizerTests(unittest.TestCase):
    def test_summarize_chunks_success(self) -> None:
        chunk_chain = FakeChain(batch_responses=["Summary A", "Summary B"])
        combine_chain = FakeChain("Combined")
        summarizer = make_summarizer(chunk_chain=chunk_chain, combine_chain=combine_chain)

        result = summarizer.summarize_chunks(["Chunk A", "Chunk B"], "brief")

        self.assertEqual(result["total_chunks"], 2)
        self.assertEqual(result["combined_summary"], "Combined")
        self.assertTrue(all(item["ok"] for item in result["individual_summaries"]))
        self.assertEqual(result["individual_summaries"][0]["summary"], "Summary A")
        self.assertEqual(chunk_chain.calls[0][1]["config"]["max_concurrency"], 4)

    def test_summarize_chunks_marks_failed_chunks(self) -> None:
        chunk_chain = FakeChain(
            batch_responses=["Summary A", ValueError("rate limited")]
        )
        summarizer = make_summarizer(
            chunk_chain=chunk_chain,
            combine_chain=FakeChain("Combined"),
        )

        result = summarizer.summarize_chunks(["Chunk A", "Chunk B"])

        self.assertTrue(result["individual_summaries"][0]["ok"])
        self.assertFalse(result["individual_summaries"][1]["ok"])
        self.assertIn("Error processing chunk", result["individual_summaries"][1]["summary"])
        self.assertEqual(result["individual_summaries"][1]["summary_length"], 0)

    def test_summarize_chunks_handles_batch_failure(self) -> None:
        summarizer = make_summarizer(
            chunk_chain=FakeChain(error=RuntimeError("auth failed")),
            combine_chain=FakeChain("unused"),
        )

        result = summarizer.summarize_chunks(["Chunk A"])

        self.assertFalse(result["individual_summaries"][0]["ok"])
        self.assertEqual(result["combined_summary"], "No valid summaries were generated.")

    def test_combine_single_summary_skips_llm(self) -> None:
        combine_chain = FakeChain(error=AssertionError("should not be called"))
        summarizer = make_summarizer(combine_chain=combine_chain)
        items = [{"summary": "Only summary", "ok": True}]

        self.assertEqual(summarizer.combine_summaries(items, "brief"), "Only summary")
        self.assertEqual(combine_chain.calls, [])

    def test_combine_all_failed_returns_message(self) -> None:
        summarizer = make_summarizer()
        items = [{"summary": "Error", "ok": False}]

        self.assertEqual(
            summarizer.combine_summaries(items, "brief"),
            "No valid summaries were generated.",
        )

    def test_combine_falls_back_to_sections_on_error(self) -> None:
        summarizer = make_summarizer(
            combine_chain=FakeChain(error=RuntimeError("combine failed"))
        )
        items = [
            {"summary": "First", "ok": True},
            {"summary": "Second", "ok": True},
        ]

        result = summarizer.combine_summaries(items, "detailed")

        self.assertIn("Combined Summary:", result)
        self.assertIn("First", result)
        self.assertIn("Second", result)

    def test_analysis_success_and_error(self) -> None:
        success = make_summarizer(analysis_chain=FakeChain("analysis text"))
        self.assertEqual(success.analyze_document_structure("text")["status"], "success")

        failure = make_summarizer(
            analysis_chain=FakeChain(error=RuntimeError("analysis failed"))
        )
        result = failure.analyze_document_structure("text")
        self.assertEqual(result["status"], "error")
        self.assertIn("analysis failed", result["analysis"])

    def test_extract_key_quotes_cleans_lines(self) -> None:
        summarizer = make_summarizer(
            quotes_chain=FakeChain('1. "First quote"\n- Second quote\n* Third quote\n\n')
        )

        self.assertEqual(
            summarizer.extract_key_quotes("text"),
            ["First quote", "Second quote", "Third quote"],
        )


if __name__ == "__main__":
    unittest.main()
