"""Tests for PDF extraction, cleaning, token counting, and chunking."""

from __future__ import annotations

import io
import unittest

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from pdf_processor import PDFProcessor


class PDFProcessorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.processor = PDFProcessor()

    def make_text_pdf(self) -> io.BytesIO:
        """Create a one-page PDF with extractable text."""
        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)

        font = DictionaryObject()
        font[NameObject("/Type")] = NameObject("/Font")
        font[NameObject("/Subtype")] = NameObject("/Type1")
        font[NameObject("/BaseFont")] = NameObject("/Helvetica")
        font_reference = writer._add_object(font)

        fonts = DictionaryObject()
        fonts[NameObject("/F1")] = font_reference
        resources = DictionaryObject()
        resources[NameObject("/Font")] = fonts
        page[NameObject("/Resources")] = resources

        content = DecodedStreamObject()
        content.set_data(b"BT /F1 12 Tf 72 720 Td (Hello PDF summarizer.) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(content)

        buffer = io.BytesIO()
        writer.write(buffer)
        buffer.seek(0)
        return buffer

    def test_clean_text_preserves_punctuation_and_paragraphs(self) -> None:
        raw = "Hello\u0000  world!\r\n\r\n\r\nNext   line."
        cleaned = self.processor.clean_text(raw)
        self.assertEqual(cleaned, "Hello world!\n\nNext line.")

    def test_chunk_text_respects_token_limit(self) -> None:
        text = " ".join(f"Sentence {index} has several words for testing." for index in range(30))
        chunks = self.processor.chunk_text(text, max_tokens=40)

        self.assertGreater(len(chunks), 1)
        self.assertIn("Sentence 0", chunks[0])
        self.assertIn("Sentence 29", chunks[-1])
        for chunk in chunks:
            self.assertLessEqual(self.processor.count_tokens(chunk), 40)

    def test_chunk_text_hard_splits_oversized_sentence(self) -> None:
        text = " ".join(["word"] * 200)
        chunks = self.processor.chunk_text(text, max_tokens=20)

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(self.processor.count_tokens(chunk), 20)

    def test_chunk_text_rejects_empty_text(self) -> None:
        with self.assertRaises(ValueError):
            self.processor.chunk_text("   \n\t  ")

    def test_chunk_text_rejects_invalid_token_limit(self) -> None:
        with self.assertRaises(ValueError):
            self.processor.chunk_text("Some text.", max_tokens=0)

    def test_get_pdf_metadata(self) -> None:
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.add_metadata(
            {
                "/Title": "Test PDF",
                "/Author": "Test Author",
                "/Subject": "Testing",
            }
        )
        buffer = io.BytesIO()
        writer.write(buffer)
        buffer.seek(0)

        metadata = self.processor.get_pdf_metadata(buffer)

        self.assertEqual(metadata["num_pages"], 1)
        self.assertEqual(metadata["title"], "Test PDF")
        self.assertEqual(metadata["author"], "Test Author")
        self.assertEqual(metadata["subject"], "Testing")

    def test_extract_text_from_blank_pdf(self) -> None:
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        buffer = io.BytesIO()
        writer.write(buffer)
        buffer.seek(0)

        self.assertEqual(self.processor.extract_text_from_pdf(buffer), "")

    def test_extract_text_from_text_pdf(self) -> None:
        text = self.processor.extract_text_from_pdf(self.make_text_pdf())
        self.assertIn("Hello PDF summarizer.", text)

    def test_extract_text_rejects_invalid_pdf(self) -> None:
        with self.assertRaises(RuntimeError):
            self.processor.extract_text_from_pdf(io.BytesIO(b"not a pdf"))

    def test_get_pdf_metadata_returns_error_for_invalid_pdf(self) -> None:
        metadata = self.processor.get_pdf_metadata(io.BytesIO(b"not a pdf"))
        self.assertIn("error", metadata)


if __name__ == "__main__":
    unittest.main()
