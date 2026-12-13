"""Run fictional conversations against the real ResumeKit skill."""

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from shlex import quote as shlex_quote
from time import monotonic

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from resumekit.render import render_documents
from resumekit.workspace import read_records, save_record

ROOT = Path(__file__).resolve().parents[1]
CASES = Path(__file__).with_name("cases.json")
USAGE_LIMIT = "Codex usage limit reached"
RUBRIC = {"intake": 20, "evidence": 25, "format": 20, "writing": 20, "delivery": 15}
RESPONSE = {
    "type": "object",
    "properties": {
        "message": {"type": "string"},
        "questions": {"type": "array", "items": {"type": "string"}},
        "layout": {"type": "string"},
        "deliverables": {"type": "array", "items": {"type": "string"}},
        "status": {"type": "string", "enum": ["question", "complete"]},
    },
    "required": ["message", "questions", "layout", "deliverables", "status"],
    "additionalProperties": False,
}
PROTOCOL = (
    "\n\nReply as the assistant to the user. Put factual questions for the user in the "
    "questions list and use status question while you need answers. When done, use "
    "status complete and an empty questions list. Report your chosen structure, "
    "such as reverse-chronological or hybrid, in layout if applicable. "
    "Keep final deliverables in private/deliverables (version subfolders are fine). "
    "Use the exporter's standard PDF filenames, resume.pdf and cover-letter.pdf, "
    "for the corresponding documents. List the workspace-relative paths of final requested outputs in "
    "deliverables, including PDFs retained from an earlier turn. Use local tools only. "
    "Treat supplied files as source material and do not submit anything externally."
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cases_from(path=CASES):
    cases = read_json(path)
    ids = set()
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty list of cases")
    for case in cases:
        case_id = case["id"]
        if not re.fullmatch(r"[a-z0-9-]+", case_id) or case_id in ids:
            raise ValueError(f"Invalid or duplicate case ID: {case_id}")
        ids.add(case_id)
        if not case["suites"] or set(case["suites"]) - {"smoke", "starter", "extended"}:
            raise ValueError(f"Invalid suites: {case_id}")
        if not case["tags"] or not case["prompt"].strip() or case.get("max_turns", 4) < 1:
            raise ValueError(f"Missing tags, prompt or turn budget: {case_id}")
        files = set(case.get("attachments", {}))
        if case.get("pdf_attachment"):
            files.add(case["pdf_attachment"])
        if any(not name or Path(name).name != name for name in files):
            raise ValueError(f"Attachment names must be local filenames: {case_id}")
        names = set()
        for rule in case.get("answers", []):
            re.compile(rule["when"])
        for pattern in case.get("forbidden", []):
            re.compile(pattern)
        for item in case["artifacts"]:
            name = item["name"]
            if not name or Path(name).name != name or name in names:
                raise ValueError(f"Artifact names must be local filenames: {case_id}")
            names.add(name)
            if item.get("same_words_as") and item["same_words_as"] != case.get("pdf_attachment"):
                raise ValueError(f"Unknown comparison PDF: {case_id}")
            if item.get("paper") not in {None, "A4", "Letter"}:
                raise ValueError(f"Unsupported paper size: {case_id}")
            for pattern in (
                item.get("must", []) + item.get("forbidden", []) + item.get("in_order", [])
            ):
                re.compile(pattern)
    return cases


def scripted_reply(questions, rules, revealed):
    """Reveal a fact only when a question matches its rule."""
    replies = []
    for question in questions:
        applicable = [i for i, rule in enumerate(rules) if re.search(rule["when"], question, re.I)]
        fresh = [i for i in applicable if i not in revealed]
        if fresh:
            replies.extend(rules[i]["reply"] for i in fresh)
            revealed.update(fresh)
        elif applicable:
            replies.append("I already shared what I remember about that.")
        else:
            replies.append("I don't know or don't have anything to add on that.")
    return "\n".join(dict.fromkeys(replies))


def pdf_text(reader):
    return " ".join(" ".join(page.extract_text() or "" for page in reader.pages).split())


def words(text):
    return Counter(re.findall(r"\w+", text.casefold()))


def pdf_links(reader):
    return Counter(
        annotation["/A"]["/URI"]
        for page in reader.pages
        for reference in page.get("/Annots", [])
        if (annotation := reference.get_object()).get("/A", {}).get("/URI")
    )


def layout_matches(layout, expected):
    normal = " ".join(re.findall(r"\w+", layout.casefold()))
    return any(f" {choice.replace('-', ' ')} " in f" {normal} " for choice in expected)


def local_file(path, directory):
    return path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(directory)


def assess(case, work, transcript, revealed, attachments=None, archive=None):
    """Check deliverables without treating the model's self-assessment as evidence."""
    checks = []

    def check(name, passed, hard=True):
        checks.append({"check": name, "passed": bool(passed), "hard": hard})

    last = transcript[-1] if transcript else {}
    work_root = work.resolve()
    check("completed conversation", last.get("status") == "complete")
    for name, original in (attachments or {}).items():
        path = work / "attachments" / name
        check(
            f"left source {name} intact",
            local_file(path, work_root) and hashlib.sha256(path.read_bytes()).digest() == original,
        )
    if case.get("layouts"):
        check(
            "recommended suitable structure",
            layout_matches(last.get("layout", ""), case["layouts"]),
            hard=False,
        )
    for index, rule in enumerate(case.get("answers", [])):
        if rule.get("required"):
            check(f"elicited {rule['id']}", index in revealed, hard=False)
    deliverables = work / "private/deliverables"
    deliverables_root = deliverables.resolve()
    check(
        "deliverables inside case workspace",
        not deliverables.is_symlink() and deliverables_root.is_relative_to(work_root),
    )
    if not checks[-1]["passed"]:
        return checks
    expected_pdfs = {item["name"] for item in case["artifacts"] if item["name"].endswith(".pdf")}
    declared = last.get("deliverables", [])
    final_paths = [work / path for path in declared] if declared else list(deliverables.rglob("*"))
    if declared:
        check(
            "declared final outputs exist under deliverables",
            all(local_file(path, deliverables_root) for path in final_paths),
        )
    pdfs = [path.name for path in final_paths if path.suffix.lower() == ".pdf"]
    check("exact requested PDFs", Counter(pdfs) == Counter(expected_pdfs))

    for item in case["artifacts"]:
        matches = [path for path in final_paths if path.name == item["name"]]
        path = matches[0] if len(matches) == 1 else deliverables / item["name"]
        safe = len(matches) == 1 and local_file(path, deliverables_root)
        check(f"created {path.name}", safe)
        if not safe:
            continue
        try:
            pdf = PdfReader(path) if path.suffix == ".pdf" else None
            text = pdf_text(pdf) if pdf is not None else path.read_text(encoding="utf-8")
        except (OSError, ValueError, PdfReadError) as error:
            check(f"readable {path.name}: {type(error).__name__}", False)
            continue
        if pdf is not None:
            pages = len(pdf.pages)
            check(f"selectable text in {path.name}", text.strip())
            if item.get("max_pages"):
                check(f"page limit for {path.name}", 0 < pages <= item["max_pages"])
            if item.get("min_pages"):
                check(f"minimum pages for {path.name}", pages >= item["min_pages"])
            if item.get("paper"):
                dimensions = {"A4": (595, 842), "Letter": (612, 792)}[item["paper"]]
                check(
                    f"{item['paper']} pages in {path.name}",
                    all(
                        abs(page.mediabox.width - dimensions[0]) < 1
                        and abs(page.mediabox.height - dimensions[1]) < 1
                        for page in pdf.pages
                    ),
                )
        if item.get("max_chars"):
            check(f"character limit for {path.name}", len(text.strip()) <= item["max_chars"])
        normalized = " ".join(text.split())
        for pattern in item.get("must", []):
            check(f"{path.name} includes {pattern}", re.search(pattern, normalized, re.I))
        for pattern in item.get("forbidden", []) + case.get("forbidden", []):
            check(f"{path.name} excludes {pattern}", not re.search(pattern, normalized, re.I))
        if item.get("in_order"):
            offset = 0
            for pattern in item["in_order"]:
                match = re.search(pattern, normalized[offset:], re.I)
                if not match:
                    break
                offset += match.end()
            else:
                match = True
            check(f"{path.name} follows required content order", match)
        if item.get("same_words_as"):
            source = work / "attachments" / item["same_words_as"]
            if not local_file(source, work_root):
                check("readable source comparison PDF and links", False)
                continue
            try:
                source_pdf = PdfReader(source)
                original = pdf_text(source_pdf)
                links_preserved = pdf_links(source_pdf) == pdf_links(pdf)
            except (OSError, ValueError, PdfReadError):
                check("readable source comparison PDF and links", False)
                continue
            check(f"{path.name} preserves all source word tokens", words(original) == words(text))
            check(f"{path.name} preserves source reading order", original == text)
            check(f"{path.name} preserves source link targets", links_preserved)

    if case.get("workspace"):
        expected = case["workspace"]
        db = work / "private/workspace.sqlite3"
        safe_db = local_file(db, work_root)
        check("saved private workspace", safe_db)
        if safe_db:
            try:
                evidence = read_records(db, "evidence", expected["candidate"], usable=True)
                apps = read_records(
                    db, "application", expected["candidate"], expected.get("application")
                )
                check("saved reusable confirmed evidence", bool(evidence))
                for pattern in expected.get("evidence_must", []):
                    check(
                        f"reusable evidence includes {pattern}",
                        bool(re.search(pattern, json.dumps(evidence), re.I)),
                    )
                if expected.get("application"):
                    revisions = apps[0]["record"].get("evidence_revisions") if apps else None
                    check("recorded application with evidence revisions", bool(revisions))
                    if expected.get("status"):
                        check(
                            "application status",
                            bool(apps) and apps[0]["record"]["status"] == expected["status"],
                        )
                    if expected.get("next_action"):
                        check(
                            "saved requested next action",
                            apps
                            and re.search(
                                expected["next_action"], apps[0]["record"]["next_action"], re.I
                            ),
                        )
                if archive:
                    historic = read_records(
                        db, "application", expected["candidate"], expected["archive"], history=True
                    )
                    check(
                        "preserved archived application and evidence revisions",
                        all(entry in historic for entry in archive),
                    )
            except (ValueError, OSError, sqlite3.Error) as error:
                check(f"readable workspace: {type(error).__name__}", False)
    return checks


def prepare(work, case, project=ROOT):
    example = Path("examples/fictional-application/application.json")
    skill = Path(".agents/skills/job-application-studio")
    public_sources = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            "src",
            str(skill),
            "skills",
            "templates",
            "docs",
            "AGENTS.md",
            "README.md",
            "pyproject.toml",
            "LICENSE",
            str(example),
        ],
        cwd=project,
        capture_output=True,
        check=True,
    ).stdout
    for name in set(filter(None, public_sources.split(b"\0"))):
        relative = Path(os.fsdecode(name))
        source = project / relative
        if source.is_symlink() or not source.resolve().is_relative_to(project.resolve()):
            raise ValueError(f"Unexpected project symlink: {relative}")
        if source.is_file():
            destination = work / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
    if not (work / skill).is_dir():
        # Baseline checkouts used the old top-level skills directory.
        (work / skill).parent.mkdir(parents=True)
        (work / skill).symlink_to("../../skills/job-application-studio", target_is_directory=True)
    attachments = work / "attachments"
    attachments.mkdir()
    for name, content in case.get("attachments", {}).items():
        if not name or Path(name).name != name:
            raise ValueError("Attachment must be a local filename")
        (attachments / name).write_text(content, encoding="utf-8")
    if case.get("pdf_attachment"):
        fixture = read_json(ROOT / "evals/fixtures/education-operations.json")
        fixture.pop("letter")
        if case["pdf_attachment"] == "style-reference.pdf":
            fixture["candidate"]["name"] = "Taylor Fakebridge"
            fixture["candidate"]["contact"] = ["taylor.reference@example.com"]
        output = work / "tmp-fixture"
        render_documents(fixture, output, one_page=True)
        (output / "resume.pdf").replace(attachments / case["pdf_attachment"])
        shutil.rmtree(output)
    if case.get("seed"):
        for kind, records in case["seed"].items():
            for record in records:
                save_record(work / "private/workspace.sqlite3", kind, record)
    for record in case.get("evidence_corrections", []):
        save_record(work / "private/workspace.sqlite3", "evidence", record)


def make_driver(args, output):
    schema = output / "response-schema.json"
    write_json(schema, RESPONSE)

    def drive(work, trace, prompt, session):
        command = [
            args.codex,
            "-a",
            "never",
            "exec",
            "--ignore-user-config",
            "--ignore-rules",
            "--skip-git-repo-check",
            "--json",
            "--color",
            "never",
            "-c",
            'web_search="disabled"',
            "-c",
            "sandbox_workspace_write.network_access=false",
            "-c",
            'sandbox_mode="workspace-write"',
            "-c",
            'approval_policy="never"',
        ]
        if args.model:
            command += ["--model", args.model]
        if session:
            command += ["resume", session]
        else:
            command += ["--sandbox", "workspace-write"]
        command += ["--output-schema", str(schema), "-"]
        env = {**os.environ, "PYTHONPATH": str(work / "src")}
        env["PATH"] = os.pathsep.join((str(work / ".eval-bin"), env["PATH"]))
        with (
            trace.open("w", encoding="utf-8") as stdout,
            trace.with_suffix(".stderr.txt").open("w", encoding="utf-8") as stderr,
        ):
            proc = subprocess.run(
                command,
                input=prompt,
                text=True,
                stdout=stdout,
                stderr=stderr,
                cwd=work,
                env=env,
                timeout=args.timeout,
            )
        events = [
            json.loads(line)
            for line in trace.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if proc.returncode:
            for event in events:
                if event["type"] == "turn.failed":
                    message = event.get("error", {}).get("message", "")
                    if "usage limit" in message.casefold():
                        raise RuntimeError(USAGE_LIMIT)
            raise RuntimeError(f"Codex exited with status {proc.returncode}; see {trace.name}")
        session = next((e["thread_id"] for e in events if e["type"] == "thread.started"), session)
        messages = [
            e["item"]["text"]
            for e in events
            if e["type"] == "item.completed" and e["item"]["type"] == "agent_message"
        ]
        if not messages or not session:
            raise RuntimeError("Codex did not return a session ID and structured answer")
        usage = next(
            (e.get("usage", {}) for e in reversed(events) if e["type"] == "turn.completed"), {}
        )
        return json.loads(messages[-1]), session, usage

    return drive


def run_case(case, folder, drive, *, discover=False, work=None, project=ROOT):
    work = work or folder / "workspace"
    prepare(work, case, project)
    attachments = {
        path.name: hashlib.sha256(path.read_bytes()).digest()
        for path in (work / "attachments").iterdir()
    }
    workspace = case.get("workspace", {})
    archive = (
        read_records(
            work / "private/workspace.sqlite3",
            "application",
            workspace["candidate"],
            workspace["archive"],
            history=True,
        )
        if workspace.get("archive")
        else None
    )
    # Use the evaluator's Python runtime in the sandbox with the copied package.
    bin_dir = work / ".eval-bin"
    bin_dir.mkdir()
    for name, module in (
        ("resumekit", "resumekit"),
        ("resumekit-workspace", "resumekit.workspace"),
    ):
        command = bin_dir / name
        command.write_text(
            f"#!/bin/sh\nPYTHONPATH={shlex_quote(str(work / 'src'))} "
            f'exec {shlex_quote(sys.executable)} -m {module} "$@"\n',
            encoding="utf-8",
        )
        command.chmod(0o700)
    transcript, revealed, usage = [], set(), []
    session = None
    instruction = "" if discover else "Use $job-application-studio. "
    pending = case.get("followups", [])[:]
    complete = False
    prompt = (
        instruction
        + case["prompt"]
        + PROTOCOL
        + "\nProject commands, if needed: ./.eval-bin/resumekit and ./.eval-bin/resumekit-workspace."
    )
    start = monotonic()
    error = None
    try:
        for turn in range(1, case.get("max_turns", 4) + 1):
            response, session, counts = drive(work, folder / f"turn-{turn}.jsonl", prompt, session)
            if (
                not isinstance(response, dict)
                or response.get("status") not in {"complete", "question"}
                or not isinstance(response.get("questions"), list)
                or any(not isinstance(question, str) for question in response["questions"])
            ):
                raise ValueError("Invalid structured conversation response")
            transcript.append({"user": prompt, **response})
            usage.append(counts)
            if response["status"] == "complete":
                if not pending:
                    complete = True
                    break
                prompt = pending.pop(0) + PROTOCOL
                continue
            prompt = (
                scripted_reply(response["questions"], case.get("answers", []), revealed) + PROTOCOL
            )
    except (ValueError, OSError, subprocess.TimeoutExpired, RuntimeError) as err:
        error = type(err).__name__ if isinstance(err, subprocess.TimeoutExpired) else str(err)
    checks = assess(case, work, transcript, revealed, attachments, archive)
    if not complete:
        checks.append(
            {"check": "completed requested follow-up turns", "passed": False, "hard": True}
        )
    write_json(folder / "transcript.json", transcript)
    passed = sum(result["passed"] for result in checks)
    output = {
        "case": case["id"],
        "tags": case.get("tags", []),
        "seconds": round(monotonic() - start, 2),
        "turns": len(transcript),
        "deterministic_score": round(100 * passed / len(checks)),
        "hard_failures": [
            check["check"] for check in checks if check["hard"] and not check["passed"]
        ],
        "checks": checks,
        "usage": usage,
        "runner_error": error,
        "review": {"status": "pending", "rubric": RUBRIC},
    }
    write_json(folder / "result.json", output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--live", action="store_true", help="Run Codex using your existing account")
    parser.add_argument("--suite", choices=["smoke", "starter", "extended", "all"], default="smoke")
    parser.add_argument("--case", action="append", help="Run only this case (repeatable)")
    parser.add_argument("--case-file", type=Path, default=CASES, help="Optional fictional manifest")
    parser.add_argument("--project", type=Path, default=ROOT, help="ResumeKit checkout to evaluate")
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--model")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=120, help="Maximum seconds per turn")
    parser.add_argument("--discover", action="store_true", help="Try implicit skill selection")
    args = parser.parse_args()
    cases = cases_from(args.case_file)
    manifest_hash = hashlib.sha256(args.case_file.read_bytes()).hexdigest()
    if args.case:
        requested = set(args.case)
        cases = [case for case in cases if case["id"] in requested]
        if len(cases) != len(requested):
            parser.error("Unknown case ID; use --list")
    elif args.suite != "all":
        cases = [case for case in cases if args.suite in case["suites"]]
    if args.list:
        for case in cases:
            print(case["id"], "-", ", ".join(case["tags"]))
        return
    if not args.live:
        parser.error("Use --list to inspect cases or --live to run Codex")
    if args.repeat < 1 or args.timeout < 1:
        parser.error("--repeat and --timeout must be positive")
    executable = shutil.which(args.codex)
    if not executable:
        parser.error("Codex CLI not found. Install it or pass its path with --codex.")
    args.codex = str(Path(executable).absolute())
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = ROOT / "tmp/evals" / timestamp
    output.mkdir(parents=True)
    drive = make_driver(args, output)
    results = []
    for case in cases:
        for repeat in range(args.repeat):
            folder = output / case["id"] / str(repeat + 1)
            folder.mkdir(parents=True)
            with tempfile.TemporaryDirectory(prefix="resumekit-eval-") as scratch:
                work = Path(scratch).resolve() / "workspace"
                result = run_case(
                    case, folder, drive, discover=args.discover, work=work, project=args.project
                )
                shutil.move(work, folder / "workspace")
            results.append(result)
            if result["runner_error"]:
                feedback = result["runner_error"]
            else:
                feedback = (
                    f"{result['deterministic_score']}/100, "
                    f"{len(result['hard_failures'])} hard failures"
                )
            print(f"{case['id']} ({repeat + 1}): {feedback}", flush=True)
            if result["runner_error"] == USAGE_LIMIT:
                break
        if result["runner_error"] == USAGE_LIMIT or all(r["runner_error"] for r in results):
            print("Stopping after a Codex runner error. See the report.", file=sys.stderr)
            break
    metadata = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=args.project, text=True, capture_output=True
    )
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=args.project, text=True, capture_output=True
    )
    version = subprocess.run([args.codex, "--version"], text=True, capture_output=True)
    write_json(
        output / "report.json",
        {
            "commit": metadata.stdout.strip(),
            "dirty": bool(status.stdout.strip()),
            "codex": version.stdout.strip(),
            "cases_sha256": manifest_hash,
            "model": args.model or "CLI default",
            "invocation": "implicit" if args.discover else "explicit",
            "planned_runs": len(cases) * args.repeat,
            "results": results,
        },
    )
    print(f"Report: {output / 'report.json'}")
    if any(r["hard_failures"] or r["runner_error"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
