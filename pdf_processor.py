"""PDF text extraction, cleaning, token counting, and chunking."""

from __future__ import annotations

import logging
import re
from typing import BinaryIO

import tiktoken
from pypdf import PdfReader

logger = logging.getLogger(__name__)


class PDFProcessor:
    """Turn an uploaded PDF into clean, token-limited text chunks."""

    def __init__(self, encoding_name: str = "cl100k_base") -> None:
        # tiktoken is an approximation for Gemini's tokenizer, but it is stable
        # and avoids making an API call just to count tokens.
        self.encoding = tiktoken.get_encoding(encoding_name)

    def extract_text_from_pdf(self, pdf_file: BinaryIO) -> str:
        """Return the text of all pages; skip individual pages that fail."""
        try:
            pdf_file.seek(0)
            reader = PdfReader(pdf_file)
            pages: list[str] = []

            for page_number, page in enumerate(reader.pages, start=1):
                try:
                    pages.append(page.extract_text() or "")
                except Exception as exc:  # noqa: BLE001 - one bad page should not stop the document
                    logger.warning("Skipping page %d: %s", page_number, exc)

            return "\n\n".join(pages).strip()
        except Exception as exc:  # noqa: BLE001 - surface a useful application error
            raise RuntimeError(f"Error reading PDF: {exc}") from exc

    def clean_text(self, text: str) -> str:
        """Normalize whitespace while preserving punctuation and paragraph breaks."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def count_tokens(self, text: str) -> int:
        """Return the number of tokens in the text."""
        return len(self.encoding.encode(text, disallowed_special=()))

    def chunk_text(self, text: str, max_tokens: int = 8000) -> list[str]:
        """Split text into chunks of at most max_tokens, preferring sentence boundaries."""
        if max_tokens <= 0:
            raise ValueError("max_tokens must be greater than zero")
        if not text.strip():
            raise ValueError(
                "No extractable text - the PDF may contain scanned images. "
                "Run OCR and try again."
            )

        pieces: list[tuple[str, int]] = []
        for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
            tokens = self.encoding.encode(sentence, disallowed_special=())

            if len(tokens) > max_tokens:
                # A single oversized sentence cannot be split on punctuation.
                # Hard-split it by token count.
                for start in range(0, len(tokens), max_tokens):
                    piece_tokens = tokens[start : start + max_tokens]
                    pieces.append(
                        (
                            self.encoding.decode(piece_tokens),
                            len(piece_tokens),
                        )
                    )
            else:
                pieces.append((sentence, len(tokens)))

        chunks: list[str] = []
        current_pieces: list[str] = []
        current_tokens = 0

        for piece, token_count in pieces:
            if current_pieces and current_tokens + token_count + 1 > max_tokens:
                chunks.append(" ".join(current_pieces))
                current_pieces = []
                current_tokens = 0

            current_pieces.append(piece)
            current_tokens += token_count + 1  # approximate the joining space

        if current_pieces:
            chunks.append(" ".join(current_pieces))

        return chunks

    def get_pdf_metadata(self, pdf_file: BinaryIO) -> dict[str, object]:
        """Return page count and common document metadata."""
        try:
            pdf_file.seek(0)
            reader = PdfReader(pdf_file)
            metadata = reader.metadata or {}

            def field(key: str) -> str:
                value = metadata.get(key)
                return str(value) if value else "Unknown"

            return {
                "num_pages": len(reader.pages),
                "title": field("/Title"),
                "author": field("/Author"),
                "subject": field("/Subject"),
            }
        except Exception as exc:  # noqa: BLE001 - metadata is optional
            return {"error": str(exc)}
