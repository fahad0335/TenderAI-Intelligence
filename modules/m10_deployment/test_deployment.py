"""Self-contained checks of release packaging, paths and credential handling."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from . import environment_check as checks
from .verify_setup import test_modules as list_test_modules


class DeploymentTests(unittest.TestCase):
    def test_interpreter_range(self):
        self.assertTrue(checks.compatible((3, 12, 1)))
        self.assertFalse(checks.compatible((3, 13)))
        self.assertFalse(checks.compatible((3, 11)))

    def test_release_files(self):
        self.assertEqual([], checks.missing_files(checks.ROOT))
        with tempfile.TemporaryDirectory() as folder:
            missing = checks.missing_files(Path(folder))
            self.assertIn("streamlit_app.py", missing)
            self.assertIn(".streamlit/config.toml", missing)

    def test_storage_path(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example folder"
            self.assertTrue(checks.storage_possible(path / "user.db"))
            self.assertFalse(path.exists())
            path.touch()
            self.assertFalse(checks.storage_possible(path / "user.db"))
            self.assertFalse(checks.storage_possible(Path(folder)))

    def test_migrations_are_isolated(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "protected.db"
            with patch.dict(os.environ, TENDERAI_DB=str(path)):
                checks.check_database()
            self.assertFalse(path.exists())

    def test_optional_key_is_never_printed(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, GEMINI_API_KEY=""):
            root = Path(folder)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertFalse(checks.key_configured(root))
                for value, expected in (("your_gemini_api_key_here", False), ("example-only", True)):
                    (root / ".env").write_text("GEMINI_API_KEY=" + value, encoding="utf-8")
                    self.assertEqual(expected, checks.key_configured(root))
            self.assertEqual("", output.getvalue())

    def test_cache_lookup_is_local_only(self):
        with patch("huggingface_hub.snapshot_download", side_effect=FileNotFoundError) as lookup:
            with self.assertRaises(FileNotFoundError):
                checks.local_model("example/missing")
            lookup.assert_called_once_with("example/missing", local_files_only=True)

    def test_namespace_modules_are_included(self):
        names = list_test_modules()
        self.assertIn("modules.m02_text_preparation.test_prepare_text", names)
        self.assertIn("modules.m09_dashboard.tender_review.test_review", names)
        self.assertIn("modules.m10_deployment.test_deployment", names)
