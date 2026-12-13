"""Fictional onboarding, evidence reuse, format selection and tracking."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from resumekit.formats import choose_format
from resumekit.workspace import read_records, save_record


class FormatTests(unittest.TestCase):
    def test_experienced_applicant_with_only_relevant_projects_leads_with_projects(self):
        result = choose_format(
            {
                "stage": "experienced",
                "profession": "business",
                "relevant_history": False,
                "relevant_projects": True,
            }
        )
        self.assertEqual(result["sections_to_consider"][0], "Projects")

    def test_fictional_candidates_choose_different_formats(self):
        examples = [
            (
                "first-job",
                "operations",
                {"relevant_activities": True},
                "reverse-chronological",
                "Activities and volunteering",
            ),
            (
                "internship",
                "technology",
                {"recent_education": True, "relevant_projects": True},
                "reverse-chronological",
                "Education",
            ),
            (
                "career-change",
                "business",
                {"spread_evidence": True},
                "skills-based",
                "Relevant skills with examples",
            ),
            (
                "experienced",
                "technology",
                {"relevant_history": True, "relevant_projects": True},
                "hybrid",
                "Relevant highlights",
            ),
            ("returner", "education", {"relevant_history": True}, "hybrid", "Relevant highlights"),
            ("founder", "creative", {"deliverable": "portfolio"}, "portfolio-led", "Selected work"),
            ("experienced", "academic", {}, "academic", "Education"),
            (
                "experienced",
                "public-service",
                {"deliverable": "supporting-statement"},
                "criteria-led",
                "Employer criteria in the requested order",
            ),
        ]
        for stage, profession, settings, layout, first in examples:
            with self.subTest(stage=stage, profession=profession):
                result = choose_format({"stage": stage, "profession": profession, **settings})
                self.assertEqual(result["layout"], layout)
                self.assertEqual(result["sections_to_consider"][0], first)

    def test_employer_limits_are_distinct_from_cv_preferences(self):
        result = choose_format(
            {"stage": "experienced", "profession": "operations", "page_limit": 2}
        )
        self.assertEqual(result["employer_page_limit"], 2)
        self.assertEqual(result["preferred_pages"], 1)
        result = choose_format({"stage": "experienced", "profession": "academic"})
        self.assertIsNone(result["preferred_pages"])


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "private" / "workspace.sqlite3"
        for name in ("fictional-alex", "fictional-river"):
            save_record(self.path, "candidate", {"candidate_id": name, "display_name": name})
        self.evidence = {
            "candidate_id": "fictional-alex",
            "id": "club-event",
            "kind": "volunteering",
            "context": "Community club",
            "contribution": "Organised the volunteer rota",
            "source": "Fictional intake interview",
            "status": "pending",
            "shareable": True,
        }
        self.application = {
            "candidate_id": "fictional-alex",
            "id": "opening-1",
            "role": "Operations coordinator",
            "employer": "Fictional Learning Centre",
            "status": "drafting",
            "next_action": "Review letter",
            "evidence_ids": ["club-event"],
        }

    def test_confirmation_and_candidate_isolation(self):
        save_record(self.path, "evidence", self.evidence)
        self.assertEqual(read_records(self.path, "evidence", "fictional-alex", usable=True), [])
        with self.assertRaisesRegex(ValueError, "confirmed and shareable"):
            save_record(self.path, "application", self.application)
        save_record(
            self.path, "evidence", {**self.evidence, "status": "confirmed", "shareable": False}
        )
        self.assertEqual(read_records(self.path, "evidence", "fictional-alex", usable=True), [])
        save_record(self.path, "evidence", {**self.evidence, "status": "confirmed"})
        self.assertEqual(
            [e["id"] for e in read_records(self.path, "evidence", "fictional-alex", usable=True)],
            ["club-event"],
        )
        self.assertEqual(read_records(self.path, "evidence", "fictional-river"), [])
        with self.assertRaisesRegex(ValueError, "for this candidate"):
            save_record(
                self.path, "application", {**self.application, "candidate_id": "fictional-river"}
            )
        save_record(self.path, "application", self.application)

    def test_tracking_keeps_submission_and_evidence_history(self):
        confirmed = save_record(self.path, "evidence", {**self.evidence, "status": "confirmed"})
        save_record(self.path, "application", self.application)
        submitted = {**self.application, "status": "submitted", "next_action": "Wait for response"}
        with self.assertRaisesRegex(ValueError, "submission_source"):
            save_record(self.path, "application", submitted)
        submitted.update(
            submission_source="Fictional candidate confirmation",
            submitted_on="2026-12-12",
            document_version="v001",
        )
        save_record(self.path, "application", submitted)
        save_record(self.path, "evidence", {**self.evidence, "status": "disputed"})
        self.assertEqual(read_records(self.path, "evidence", "fictional-alex", usable=True), [])
        save_record(
            self.path,
            "application",
            {**submitted, "status": "interview", "next_action": "Prepare example about scheduling"},
        )
        history = read_records(
            self.path, "application", "fictional-alex", "opening-1", history=True
        )
        self.assertEqual(
            [entry["record"]["status"] for entry in history], ["interview", "submitted", "drafting"]
        )
        self.assertEqual(history[1]["record"]["document_version"], "v001")
        for revision in history[:2]:
            self.assertEqual(
                revision["record"]["evidence_revisions"], {"club-event": confirmed["revision"]}
            )

    def test_submitting_ready_version_keeps_its_evidence_after_a_new_draft(self):
        initial = {**self.evidence, "status": "confirmed"}
        first = save_record(self.path, "evidence", initial)["revision"]
        ready = {**self.application, "status": "ready", "document_version": "v001"}
        save_record(self.path, "application", ready)
        second = save_record(
            self.path, "evidence", {**initial, "contribution": "Revised after export"}
        )["revision"]
        save_record(self.path, "application", {**ready, "document_version": "v002"})
        sent = {
            **ready,
            "status": "submitted",
            "submission_source": "Fictional candidate report",
            "submitted_on": "2026-12-12",
        }
        with self.assertRaisesRegex(ValueError, "new document version"):
            save_record(self.path, "application", {**sent, "evidence_ids": []})
        save_record(self.path, "application", sent)
        history = read_records(
            self.path, "application", "fictional-alex", "opening-1", history=True
        )
        self.assertEqual(history[0]["record"]["document_version"], "v001")
        self.assertEqual(history[0]["record"]["evidence_revisions"], {"club-event": first})
        self.assertEqual(history[1]["record"]["evidence_revisions"], {"club-event": second})

    def test_workspace_command_round_trip(self):
        cli = [sys.executable, "-m", "resumekit.workspace", "--db", str(self.path)]
        payload = {**self.evidence, "status": "confirmed", "outcome": "Filled every shift"}
        saved = subprocess.run(
            [*cli, "save", "evidence", "--input", "-"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(json.loads(saved.stdout)["id"], "club-event")
        read = subprocess.run(
            [*cli, "show", "evidence", "--candidate", "fictional-alex", "--usable"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(json.loads(read.stdout)[0]["record"], payload)
