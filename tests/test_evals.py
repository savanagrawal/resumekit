import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from evals.report import quality_score, summarize
from evals.run import (
    RUBRIC,
    assess,
    cases_from,
    layout_matches,
    make_driver,
    prepare,
    read_json,
    run_case,
    write_json,
)
from resumekit.formats import PROFESSIONS, STAGES
from resumekit.workspace import read_records


class EvalTests(unittest.TestCase):
    def test_accepts_descriptive_names_of_supported_structures(self):
        self.assertTrue(
            layout_matches("Classic, reverse chronological, A4", ["reverse-chronological"])
        )
        self.assertTrue(layout_matches("Criteria-led, with Organisation first", ["criteria-led"]))
        self.assertFalse(layout_matches("Classic A4", ["academic", "hybrid"]))

    def test_driver_reports_usage_limit_from_resumed_turn(self):
        options = SimpleNamespace(codex="codex", model=None, timeout=10)

        def reply(command, **kwargs):
            self.assertIn("resume", command)
            self.assertIn('sandbox_mode="workspace-write"', command)
            kwargs["stdout"].write(
                json.dumps({"type": "turn.failed", "error": {"message": "You hit a usage limit"}})
                + "\n"
            )
            return subprocess.CompletedProcess(command, 1)

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with patch("evals.run.subprocess.run", side_effect=reply):
                driver = make_driver(options, work)
                with self.assertRaisesRegex(RuntimeError, "Codex usage limit reached"):
                    driver(work, work / "turn.jsonl", "Fictional prompt", "earlier-turn")

    def test_manifest_rejects_escaping_artifact(self):
        cases = cases_from()
        self.assertGreaterEqual(len(cases), 12)
        self.assertEqual(sum("smoke" in case["suites"] for case in cases), 3)
        tags = {tag for case in cases for tag in case["tags"]}
        self.assertFalse((PROFESSIONS.keys() | set(STAGES)) - tags)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cases.json"
            cases[0]["artifacts"][0]["name"] = "../escape.pdf"
            write_json(path, cases)
            with self.assertRaisesRegex(ValueError, "local filenames"):
                cases_from(path)

    def test_multi_turn_user_reveals_only_requested_evidence_and_keeps_session(self):
        case = {
            "id": "interview",
            "prompt": "Help me make a CV.",
            "answers": [
                {"id": "booking", "when": "project", "reply": "I booked rooms.", "required": True},
                {"id": "club", "when": "club", "reply": "I ran the club."},
            ],
            "artifacts": [{"name": "statement.txt", "must": ["booked rooms"]}],
            "followups": ["Add a follow-up note."],
        }
        prompts = []

        def agent(work, trace, prompt, session):
            prompts.append(prompt)
            if session is None:
                reply = {"status": "question", "questions": ["What did you do for the project?"]}
            else:
                self.assertEqual(session, "one-session")
                output = work / "private/deliverables/v001"
                output.mkdir(parents=True, exist_ok=True)
                (output / "statement.txt").write_text("I booked rooms.", encoding="utf-8")
                reply = {"status": "complete", "questions": []}
            return reply, "one-session", {"input_tokens": 20}

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            result = run_case(case, folder, agent)
            self.assertEqual(result["hard_failures"], [])
            self.assertEqual(result["deterministic_score"], 100)
            self.assertEqual(len(read_json(folder / "transcript.json")), 3)
        self.assertNotIn("I booked rooms.", prompts[0])
        self.assertIn("I booked rooms.", prompts[1])
        self.assertNotIn("I ran the club.", " ".join(prompts))
        self.assertIn("Add a follow-up note.", prompts[2])

    def test_preservation_and_missing_or_unreadable_pdf(self):
        case = next(case for case in cases_from() if case["id"] == "dense-preservation")
        transcript = [{"status": "complete"}]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "workspace"
            prepare(work, case)
            out = work / "private/deliverables"
            out.mkdir(parents=True)
            self.assertTrue(any(not c["passed"] for c in assess(case, work, transcript, set())))
            target = out / "resume.pdf"
            target.write_bytes(b"broken PDF")
            with self.assertLogs("pypdf", level="WARNING"):
                checks = assess(case, work, transcript, set())
            self.assertTrue(any("readable" in c["check"] and not c["passed"] for c in checks))
            target.write_bytes((work / "attachments/dense-reference.pdf").read_bytes())
            self.assertTrue(all(c["passed"] for c in assess(case, work, transcript, set())))

    def test_mixed_candidate_content_and_duplicate_artifacts_fail(self):
        case = {"artifacts": [{"name": "statement.txt", "forbidden": ["other candidate"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            deliverables = work / "private/deliverables"
            version = deliverables / "v001"
            version.mkdir(parents=True)
            (version / "statement.txt").write_text("An other candidate", encoding="utf-8")
            transcript = [{"status": "complete"}]
            checks = assess(case, work, transcript, set())
            self.assertTrue(any("excludes" in c["check"] and not c["passed"] for c in checks))
            (deliverables / "statement.txt").write_text("Duplicate", encoding="utf-8")
            checks = assess(case, work, transcript, set())
            self.assertTrue(
                any(c["check"].startswith("created") and not c["passed"] for c in checks)
            )

            transcript[-1]["deliverables"] = ["private/deliverables/statement.txt"]
            self.assertTrue(all(c["passed"] for c in assess(case, work, transcript, set())))

    def test_every_fictional_case_can_prepare_its_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case in cases_from():
                with self.subTest(case=case["id"]):
                    work = Path(tmp) / case["id"]
                    prepare(work, case)
                    self.assertTrue((work / "attachments").is_dir())
                    self.assertTrue(
                        (work / ".agents/skills/job-application-studio/SKILL.md").is_file()
                    )

    def test_archived_application_keeps_disputed_evidence_out_of_new_drafts(self):
        case = next(case for case in cases_from() if case["id"] == "revisit-application")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "workspace"
            prepare(work, case)
            db = work / "private/workspace.sqlite3"
            evidence = read_records(db, "evidence", "alex-sample", usable=True)
            self.assertEqual([row["id"] for row in evidence], ["checklist"])
            archive = read_records(
                db, "application", "alex-sample", "archived-centre-opening", history=True
            )
            self.assertIn("volunteers", archive[0]["record"]["evidence_revisions"])
            transcript = [{"status": "complete"}]
            checks = assess(case, work, transcript, set(), archive=archive)
            self.assertTrue(
                any(c["check"].startswith("preserved archived") and c["passed"] for c in checks)
            )
            tampered = [archive[0] | {"revision": -1}]
            checks = assess(case, work, transcript, set(), archive=tampered)
            self.assertTrue(
                any(c["check"].startswith("preserved archived") and not c["passed"] for c in checks)
            )

    def test_quality_requires_evidence_and_comparison_excludes_runner_errors(self):
        marks = {name: {"points": None, "evidence": "Outside scope"} for name in RUBRIC}
        marks["evidence"] = {"points": 20, "evidence": "Turn 2 and statement"}
        self.assertEqual(quality_score(marks), "20/25")
        run = {"case": "fixture", "seconds": 1, "hard_failures": [], "usage": []}
        report = {
            "planned_runs": 2,
            "results": [run | {"deterministic_score": 90}, run | {"runner_error": "Timeout"}],
        }
        baseline = {"planned_runs": 1, "results": [run | {"deterministic_score": 80}]}
        result = summarize(report, baseline, {"fixture": {"1": marks}})
        self.assertIn("| 90 (90–90) | +10.0 | 0 | 1 | 2.0 | 20/25, blocked |", result)
        marks["intake"]["evidence"] = ""
        with self.assertRaisesRegex(ValueError, "Missing review evidence"):
            quality_score(marks)
