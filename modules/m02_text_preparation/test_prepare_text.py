"""Run from the project root with uv run python modules/m02_text_preparation/test_prepare_text.py."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

if __package__:
    from .prepare_text import clean_text, main, prepare_pages
else:
    from prepare_text import clean_text, main, prepare_pages


def sample_page(length):
    return {"page": 1, "text": " ".join(str(i) for i in range(1, length + 1))}


class TestPreparation(unittest.TestCase):
    def test_cleaning_preserves_table_spacing_amounts_and_unicode(self):
        text = "سال   2025  \r\n\n\n\nPKR\t100,000,000   70%  "
        self.assertEqual(clean_text(text), "سال   2025\n\nPKR\t100,000,000   70%")

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            prepare_pages([])

    def test_missing_or_duplicate_page(self):
        for second in [1, 3]:
            with self.assertRaisesRegex(ValueError, "position 2"):
                prepare_pages([sample_page(5), {"page": second, "text": "example"}])

    def test_missing_text(self):
        with self.assertRaisesRegex(ValueError, "Page 1"):
            prepare_pages([{"page": 1}])

    def test_blank_page_keeps_next_page_number(self):
        pages = [sample_page(5), {"page": 2, "text": "  \n "}, {"page": 3, "text": "Last"}]
        cleaned, chunks = prepare_pages(pages)
        self.assertEqual(cleaned[1], {"page": 2, "text": ""})
        self.assertEqual([c["page"] for c in chunks], [1, 3])
        self.assertEqual([c["chunk_id"] for c in chunks], [1, 2])

    def test_exact_boundary_has_no_extra_chunk(self):
        _, chunks = prepare_pages([sample_page(150)])
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["end_word"], 150)

    def test_180_words_share_25(self):
        _, chunks = prepare_pages([sample_page(180)])
        ranges = [(c["start_word"], c["end_word"]) for c in chunks]
        self.assertEqual(ranges, [(1, 150), (126, 180)])
        self.assertEqual(chunks[0]["text"].split()[-25:], chunks[1]["text"].split()[:25])

    def test_no_missing_words(self):
        for length in [1, 25, 125, 149, 150, 151, 275, 276, 500, 1001]:
            page = sample_page(length)
            _, chunks = prepare_pages([page])
            result = []
            for i, chunk in enumerate(chunks):
                words = chunk["text"].split()
                self.assertLessEqual(len(words), 150)
                result.extend(words[25:] if i else words)
            self.assertEqual(result, page["text"].split())

    def test_invalid_overlap(self):
        for overlap in [-1, 150, 151]:
            with self.assertRaises(ValueError):
                prepare_pages([sample_page(200)], overlap=overlap)

    def test_files_and_page_lookup(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "tender_pages.json"
            raw = [{"page": n, "text": "TURNOVER" if n == 17 else "Sample"} for n in range(1, 72)]
            source.write_text(json.dumps(raw), encoding="utf-8")
            before = source.read_bytes()
            log = io.StringIO()
            with redirect_stdout(log):
                main(folder)
            self.assertEqual(source.read_bytes(), before)
            self.assertIn("Turnover pages: [17]", log.getvalue())
            for name in ["cleaned_pages.json", "chunks.json"]:
                result = json.loads((folder / name).read_text(encoding="utf-8"))
                self.assertEqual([p["page"] for p in result], list(range(1, 72)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
