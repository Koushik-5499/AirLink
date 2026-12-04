"""
Strict Database-Free Verification Test
Ensures that no SQLite database, schema, or persistent history files exist or are created.
"""

import unittest
import os
from pathlib import Path

class TestNoDatabase(unittest.TestCase):
    def test_no_database_files_exist(self):
        project_root = Path(__file__).resolve().parent.parent
        # Walk directory and assert no .db, .sqlite, or .sqlite3 files exist
        forbidden_extensions = {".db", ".sqlite", ".sqlite3"}
        found_db_files = []

        for p in project_root.rglob("*"):
            # Ignore git or venv directories
            if ".git" in p.parts or "venv" in p.parts or "__pycache__" in p.parts:
                continue
            if p.suffix.lower() in forbidden_extensions:
                found_db_files.append(str(p))

        self.assertEqual(
            found_db_files,
            [],
            f"Database files must not exist in project! Found: {found_db_files}"
        )

    def test_no_database_modules_imported_in_app(self):
        app_dir = Path(__file__).resolve().parent.parent / "backend"
        for py_file in app_dir.rglob("*.py"):
            with open(py_file, "r", encoding="utf-8") as f:
                content = f.read()
                self.assertNotIn(
                    "import sqlite3",
                    content,
                    f"Forbidden database import found in {py_file}"
                )
                self.assertNotIn(
                    "DATABASE_PATH",
                    content,
                    f"Forbidden DATABASE_PATH found in {py_file}"
                )

if __name__ == "__main__":
    unittest.main()

