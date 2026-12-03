# LangChain PDF Summarizer: Walkthrough

A guide to how the application works, where each responsibility lives, and how to
extend it.

## 1. What the app does

The app accepts a PDF upload, extracts and cleans its text, splits the text into
token-limited chunks, summarizes each chunk with Google Gemini through LangChain,
and combines the successful chunk summaries into one final result. It can also
analyze the document structure and extract key quotes.

## 2. File map

| File | Responsibility |
|---|---|
| `app.py` | Streamlit UI: settings, upload, pipeline orchestration, results, downloads |
| `pdf_processor.py` | PDF metadata, text extraction, cleaning, token counting, chunking |
| `prompts.py` | System prompt, summary styles, and four `ChatPromptTemplate`s |
| `summarizer.py` | Gemini client, LangChain chains, map-reduce summarization, analysis, quotes |
| `utils.py` | API-key validation, display helpers, exports, statistics |
| `scripts/check_setup.py` | Local environment, Gemini, Git, and GitHub checks |
| `tests/` | Unit and Streamlit smoke tests |
| `.github/workflows/ci.yml` | Continuous integration: lint and tests |

## 3. Request flow

1. **Startup.** `app.py` loads `.env`. `validate_api_key()` checks that a
   non-placeholder key is present.
2. **Settings.** The sidebar selects the model, summary style, chunk size, document
   analysis, and key quotes.
3. **Upload.** `st.file_uploader` accepts a PDF. `PDFProcessor.get_pdf_metadata()`
   reads the page count, title, author, and subject.
4. **Process.** Clicking **Process PDF** runs `process_pdf()`.
5. **Extract.** `PDFProcessor.extract_text_from_pdf()` reads each page with `pypdf`
   and skips pages that fail individually.
6. **Clean.** `clean_text()` normalizes line endings and whitespace while preserving
   punctuation and paragraph breaks.
7. **Chunk.** `chunk_text()` splits on sentence boundaries and hard-splits any
   oversized sentence so every chunk stays within the token limit.
8. **Analyze (optional).** `PDFSummarizer.analyze_document_structure()` sends the
   first 3,000 characters to Gemini.
9. **Map.** `PDFSummarizer.summarize_chunks()` calls the chunk chain concurrently
   with `max_concurrency=4`.
10. **Reduce.** `combine_summaries()` merges the successful summaries. If only one
    chunk succeeded, it skips the combine call.
11. **Quotes (optional).** `extract_key_quotes()` sends the first 5,000 characters
    and cleans the returned lines.
12. **Store and render.** Results are stored in `st.session_state`, so download
    buttons can rerun the app without losing them.

## 4. Prompt design

`prompts.py` has one shared system message. It tells the model to use only the
provided text and never invent facts. `STYLES` maps each summary type to its
instruction text. The four templates are:

- `CHUNK_SUMMARY`: summarizes one chunk in the selected style.
- `COMBINE`: merges chunk summaries and removes repetition.
- `ANALYSIS`: describes document type, themes, sections, audience, and purpose.
- `QUOTES`: extracts 5-10 verbatim quotes, one per line.

To add a style, add an entry to `STYLES` and add its name to the **Summary Type**
options in `app.py`.

## 5. Gemini and LangChain

`summarizer.py` creates one `ChatGoogleGenerativeAI` client and builds four chains:

```python
prompt | llm | parser
```

The parser handles both plain string content and the list-of-blocks content shape
returned by Gemini 3 models. Chunk calls use `batch(..., return_exceptions=True)` so
one failed chunk does not discard the rest of the document.

## 6. Running locally

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
# add GEMINI_API_KEY to .env
python scripts/check_setup.py --generate
streamlit run app.py
```

## 7. Testing

```powershell
python -m unittest discover -s tests -v
ruff check .
```

The Streamlit smoke test is skipped automatically when `GEMINI_API_KEY` is not set.

## 8. Troubleshooting

- **`API_KEY_INVALID`**: replace the key in `.env`. Quoted values are supported.
- **`429` or `503`**: Gemini is rate-limited or temporarily capacity-constrained.
  Wait and retry, use a smaller document, or select another model in the sidebar.
- **No extractable text**: the PDF is likely scanned images. Run OCR first.
- **Model not found**: set `GEMINI_MODEL` to a model available to your key.
- **Key not loaded**: confirm `.env` is next to `app.py` and restart Streamlit.

## 9. Security

- `.env` is ignored by Git and must never be committed.
- `.env.example` contains placeholders only.
- The setup-check script redacts the API key from error output.
- The Streamlit config disables usage statistics and limits uploads to 50 MB.
