# LangChain PDF Summarizer

An end-to-end PDF summarizer built with Python, Streamlit, LangChain, and Google Gemini.

Upload a PDF, choose a summary style, and generate a concise overview, document analysis, and optional key quotes. Long documents are processed with a map-reduce workflow: the text is split into token-limited chunks, each chunk is summarized, and the chunk summaries are combined into one final result.

## Features

- PDF metadata and text extraction with `pypdf`
- Sentence-aware, token-limited chunking
- Four summary styles: brief, detailed, bullet points, and executive
- Concurrent chunk summarization with a final combine step
- Optional document-structure analysis and key-quote extraction
- TXT and CSV exports with per-chunk statistics
- Session-state results that survive download-button reruns

## Project status

Phase 4 complete: full Streamlit upload, metadata, progress, results, analysis, quotes, and exports.

Phase 5 next: hardening, linting, CI, and final documentation.

The application code will be added phase by phase:

| Phase | Scope |
|---|---|
| 0 | Toolchain, Gemini key validation, GitHub login, repository bootstrap |
| 1 | Project scaffold and dependencies |
| 2 | PDF extraction, cleaning, token counting, and chunking |
| 3 | LangChain and Gemini summarization pipeline |
| 4 | Streamlit interface and exports |
| 5 | Tests, hardening, and documentation |
| 6 | Final release and push |

## Requirements

- Python 3.10 or newer
- A Google AI Studio Gemini API key
- Git and GitHub CLI for repository work

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Set `GEMINI_API_KEY` in `.env` to a valid key from
<https://aistudio.google.com/apikey>. Keep `GEMINI_MODEL` set to a model your key
can access.

Validate the local setup:

```powershell
python scripts/check_setup.py --generate
```

## Run

Start the Streamlit application:

```powershell
streamlit run app.py
```

The app validates the API key, shows PDF metadata, and lets you choose the model,
summary style, chunk size, document analysis, and key quotes. Results can be
downloaded as a text report or a CSV of per-chunk statistics.

## Environment variables

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Google Gemini API key. Never commit this value. |
| `GEMINI_MODEL` | Gemini model used for summaries and analysis. |

## Repository

<https://github.com/madankumarrp-sudo/langchain-pdf-summarizer>

## Security

- `.env` is ignored by Git and must never be committed.
- `.env.example` contains placeholders only.
- API keys are read from the environment, not hard-coded in source files.
- The setup-check script never prints the API key.

## Tests

Run the unit tests:

```powershell
python -m unittest discover -s tests -v
```

## Planned structure

```text
app.py                 Streamlit UI
pdf_processor.py       PDF text extraction and chunking
prompts.py             LangChain prompt templates
summarizer.py          Gemini summarization chains
utils.py               Display, export, and validation helpers
scripts/check_setup.py Environment, Gemini, and GitHub checks
tests/                 Unit tests
requirements.txt       Python dependencies
.env.example           Environment variable template
```
