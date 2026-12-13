"""Observable export behavior with fictional data only."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader

from resumekit.render import render_documents

FIXTURE = Path(__file__).parents[1] / "evals/fixtures/education-operations.json"


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE.read_text())

    def test_pair_contains_expected_text_and_preserves_existing_version(self):
        with tempfile.TemporaryDirectory() as folder:
            report = render_documents(self.data, folder)
            self.assertEqual(set(report["documents"]), {"resume.pdf", "cover-letter.pdf"})
            for filename in report["documents"]:
                path = Path(folder) / filename
                original = path.read_bytes()
                reader = PdfReader(path)
                self.assertEqual(len(reader.pages), 1)
                self.assertIn("Alex Morgan", reader.pages[0].extract_text())
                self.assertIn("FICTIONAL EXAMPLE", reader.pages[0].extract_text())
                with self.assertRaises(FileExistsError):
                    render_documents(self.data, folder)
                self.assertEqual(original, path.read_bytes())
            resume = (Path(folder) / "resume.txt").read_text()
            self.assertLess(resume.index("EXPERIENCE"), resume.index("EDUCATION"))
            self.assertEqual(report["visual_review"], "pending")

    def test_invalid_content_produces_no_documents(self):
        invalid = copy.deepcopy(self.data)
        invalid["letter"]["signature"] = ""
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                render_documents(invalid, folder)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_write_failure_cleans_up_partial_export(self):
        with tempfile.TemporaryDirectory() as folder:
            original_open = Path.open

            def fail_second_pdf(path, mode="r", *args, **kwargs):
                if path == Path(folder) / "cover-letter.pdf" and mode == "xb":
                    raise OSError("simulated write failure")
                return original_open(path, mode, *args, **kwargs)

            with patch.object(Path, "open", fail_second_pdf):
                with self.assertRaisesRegex(OSError, "simulated write failure"):
                    render_documents(self.data, folder)
            self.assertEqual(list(Path(folder).iterdir()), [])
            render_documents(self.data, folder)

    def test_cv_only_export_includes_clickable_experience_link(self):
        del self.data["letter"]
        url = "https://example.com/work?a=1&b=2"
        entry = self.data["resume"]["sections"][0]["entries"][0]
        entry["links"] = [{"label": "Work sample", "url": url}]
        with tempfile.TemporaryDirectory() as folder:
            report = render_documents(self.data, folder)
            self.assertEqual(set(report["documents"]), {"resume.pdf"})
            self.assertEqual(
                {path.name for path in Path(folder).iterdir()},
                {"resume.pdf", "resume.txt", "manifest.json"},
            )
            page = PdfReader(Path(folder) / "resume.pdf").pages[0]
            self.assertIn("Work sample", page.extract_text())
            self.assertEqual(page["/Annots"][0].get_object()["/A"]["/URI"], url)

    def test_letter_only_export(self):
        del self.data["resume"]
        with tempfile.TemporaryDirectory() as folder:
            report = render_documents(self.data, folder)
            self.assertEqual(list(report["documents"]), ["cover-letter.pdf"])
            self.assertEqual(
                {path.name for path in Path(folder).iterdir()},
                {"cover-letter.pdf", "cover-letter.txt", "manifest.json"},
            )
            pages = PdfReader(Path(folder) / "cover-letter.pdf").pages
            self.assertEqual(len(pages), 1)
            self.assertIn(self.data["letter"]["subject"], pages[0].extract_text())

    def test_misspelled_document_fields_do_not_silently_drop_a_pdf(self):
        for field, typo in (("letter", "leter"), ("resume", "resme")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as folder:
                invalid = dict(self.data)
                invalid[typo] = invalid.pop(field)
                with self.assertRaisesRegex(ValueError, f"Unknown top-level field.*{typo}"):
                    render_documents(invalid, folder)
                self.assertEqual(list(Path(folder).iterdir()), [])

    def test_at_least_one_document_is_required(self):
        del self.data["resume"], self.data["letter"]
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Include resume, letter, or both"):
                render_documents(self.data, folder)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_one_page_cv_uses_compact_layout_without_removing_text(self):
        del self.data["letter"]
        entries = self.data["resume"]["sections"][0]["entries"]
        entries.append(
            {
                "heading": "Additional fictional experience",
                "dates": "Jan 2016 - Dec 2017",
                "bullets": [
                    f"Fictional scheduling example {i} for evening courses." for i in range(8)
                ],
            }
        )
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            regular = render_documents(self.data, root / "standard")
            fitted = render_documents(self.data, root / "fit", one_page=True)
            self.assertGreater(regular["documents"]["resume.pdf"]["pages"], 1)
            self.assertEqual(fitted["layout"], "compact")
            self.assertEqual(fitted["documents"]["resume.pdf"]["pages"], 1)
            text = " ".join((root / "fit/resume.txt").read_text(encoding="utf-8").split())
            self.assertIn("Additional fictional experience Jan 2016 - Dec 2017", text)
            for bullet in entries[-1]["bullets"]:
                self.assertIn(bullet, text)

    def test_one_page_limit_rejects_overflow_without_publishing_files(self):
        entry = self.data["resume"]["sections"][0]["entries"][0]
        entry["bullets"] *= 40
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "does not fit on one page"):
                render_documents(self.data, folder, one_page=True)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_cli_rejects_duplicate_nested_field(self):
        raw = FIXTURE.read_text()
        field = f'"signature": {json.dumps(self.data["letter"]["signature"])}'
        duplicate = raw.replace(field, field + ', "signature": "Fictional alternate"', 1)
        self.assertNotEqual(duplicate, raw)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            output = Path(folder) / "export"
            path.write_text(duplicate, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "resumekit", "--input", str(path), "--output", str(output)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("Duplicate JSON field: signature", result.stderr)
            self.assertFalse(output.exists())

    def test_nonbreaking_hyphen_exports_in_body_and_checked_fields(self):
        self.data["resume"]["summary"] = "Coordinated cross\u2011functional work."
        self.data["letter"]["subject"] = "Cross\u2011functional coordinator"
        with tempfile.TemporaryDirectory() as folder:
            render_documents(self.data, folder)
            self.assertIn(
                "cross-functional", (Path(folder) / "resume.txt").read_text(encoding="utf-8")
            )
            self.assertIn(
                "Cross-functional", (Path(folder) / "cover-letter.txt").read_text(encoding="utf-8")
            )

    def test_markup_is_literal_and_unsupported_glyphs_are_rejected(self):
        self.data["resume"]["summary"] = "Owned R&D operations and <release> coordination."
        with tempfile.TemporaryDirectory() as folder:
            render_documents(self.data, folder, paper="Letter")
            text = (Path(folder) / "resume.txt").read_text()
            self.assertIn("R&D", text)
            self.assertIn("<release>", text)
        self.data["candidate"]["name"] = "Example \u4e2d"
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "font does not support"):
                render_documents(self.data, folder)
            self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
