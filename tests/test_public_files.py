"""A staged workspace must never pass the public file check."""

import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicFileTests(unittest.TestCase):
    def test_staged_database_sidecar_and_private_files_fail_hygiene(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            subprocess.run(["git", "init", "-q", folder], check=True)
            shutil.copy(ROOT / ".gitignore", repo)
            (repo / "scripts").mkdir()
            script = repo / "scripts/check_public_files.py"
            shutil.copy(ROOT / "scripts/check_public_files.py", script)
            baseline = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
            self.assertEqual(baseline.returncode, 0, baseline.stdout + baseline.stderr)
            (repo / "private").mkdir()
            paths = ["workspace.sqlite3", "workspace.sqlite3-wal", "renamed.bin", "private/cv.json"]
            with closing(sqlite3.connect(repo / paths[0])) as db:
                db.execute("CREATE TABLE fictional_record (id TEXT)")
                db.commit()
            (repo / paths[1]).touch()
            shutil.copy(repo / paths[0], repo / paths[2])
            (repo / paths[3]).write_text("{}", encoding="utf-8")
            subprocess.run(["git", "add", "-f", *paths], cwd=repo, check=True)
            (repo / paths[2]).write_text("Safe working tree version", encoding="utf-8")
            result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("workspace.sqlite3: workspace database", result.stdout)
            self.assertIn("workspace.sqlite3-wal: workspace database", result.stdout)
            self.assertIn("renamed.bin: SQLite database content in staged", result.stdout)
            self.assertIn("private/cv.json: private/configuration path", result.stdout)
