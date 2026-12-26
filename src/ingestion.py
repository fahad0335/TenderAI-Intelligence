def read_pdf(raw):
    import pymupdf
    if not raw or len(raw) > 10_000_000:
        raise ValueError("Choose a PDF under 10 MB.")
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass or len(doc) > 100:
                raise ValueError("Use an unlocked PDF of at most 100 pages.")
            pages = [page.get_text() for page in doc]
    except (pymupdf.FileDataError, RuntimeError) as err:
        raise ValueError("Cannot read this PDF.") from err
    if not any(p.strip() for p in pages):
        raise ValueError("No readable text. Scans need OCR.")
    return pages
