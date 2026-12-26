# Module 01 · PDF extraction

[Project](../../README.md) · [Implementation](preview_pdf.py) · [Technical guide](../../docs/data_pipeline.md)

Read a text PDF with PyMuPDF and preserve a record for every original page, including blank ones.

## Inputs and outputs

Put an authorized PDF at `uploads/tender.pdf` in a fresh, isolated checkout. This CLI script runs immediately on import and writes `tender_pages.txt` and `tender_pages.json` under `uploads/`. Existing files with those names are replaced. The dashboard has its own in-memory ingestion path.

## Verification

Check the reported page count against the PDF and inspect every blank page. A scanned page may require OCR before text retrieval.

```sh
uv run python -m modules.m01_pdf_extraction.preview_pdf
```
