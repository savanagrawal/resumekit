"""Private evidence and application records for the Codex workflow."""

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

from .__main__ import _reject_duplicates
from .formats import choose_format

KINDS = ("candidate", "evidence", "application")
EVIDENCE_KINDS = ("employment", "study", "project", "volunteering", "independent", "other")
STATUSES = (
    "planning",
    "drafting",
    "ready",
    "submitted",
    "interview",
    "offer",
    "closed",
    "withdrawn",
)

VERSIONED_STATUSES = {"ready", "submitted", "interview", "offer", "closed", "withdrawn"}


def _identifier(value, field):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", value):
        raise ValueError(f"{field} must be a lowercase ID with letters, numbers, or hyphens")
    return value


def _required_text(record, *fields):
    for field in fields:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be non-empty text")


def _connect(path, *, create=False):
    if create:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
    elif not path.is_file():
        raise ValueError("Workspace does not exist. Save a candidate first.")
    db = sqlite3.connect(path, isolation_level=None)
    try:
        if create:
            db.execute("""
                CREATE TABLE IF NOT EXISTS records (
                    revision INTEGER PRIMARY KEY,
                    candidate TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """)
            db.execute("""
                CREATE INDEX IF NOT EXISTS record_lookup
                ON records(candidate, kind, id, revision)
            """)
    except sqlite3.Error:
        db.close()
        raise
    return db


def _latest(db, candidate, kind, record_id):
    return db.execute(
        "SELECT payload, revision FROM records WHERE candidate = ? AND kind = ? AND id = ? "
        "ORDER BY revision DESC LIMIT 1",
        (candidate, kind, record_id),
    ).fetchone()


def _validate(kind, record):
    if kind not in KINDS:
        raise ValueError(f"Record kind must be one of {', '.join(KINDS)}")
    if not isinstance(record, dict):
        raise ValueError("Record must be a JSON object")
    candidate = _identifier(record.get("candidate_id"), "candidate_id")
    record_id = candidate if kind == "candidate" else _identifier(record.get("id"), "id")
    if kind == "candidate":
        _required_text(record, "display_name")
    elif kind == "evidence":
        _required_text(record, "context", "contribution", "source")
        if record.get("kind") not in EVIDENCE_KINDS:
            raise ValueError(f"kind must be one of {', '.join(EVIDENCE_KINDS)}")
        if record.get("status") not in ("pending", "confirmed", "disputed"):
            raise ValueError("status must be pending, confirmed or disputed")
        if type(record.get("shareable")) is not bool:
            raise ValueError("shareable must be true or false")
    else:
        _required_text(record, "employer", "role", "next_action")
        if record.get("status") not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        refs = record.get("evidence_ids", [])
        if not isinstance(refs, list):
            raise ValueError("evidence_ids must be a list")
        for ref in refs:
            _identifier(ref, "evidence ID")
        if record["status"] == "ready":
            _required_text(record, "document_version")
        if record["status"] in {"submitted", "interview", "offer"}:
            _required_text(record, "submission_source", "submitted_on", "document_version")
    return candidate, record_id


def _version_snapshot(db, candidate, record_id, record):
    version = record.get("document_version")
    if not version or record["status"] not in VERSIONED_STATUSES:
        return None
    rows = db.execute(
        "SELECT payload FROM records WHERE candidate = ? AND kind = 'application' AND id = ? "
        "ORDER BY revision DESC",
        (candidate, record_id),
    )
    for (payload,) in rows:
        past = json.loads(payload)
        if past.get("document_version") == version and past["status"] in VERSIONED_STATUSES:
            return past["evidence_revisions"]
    return None


def save_record(path, kind, record):
    candidate, record_id = _validate(kind, record)
    db = _connect(path, create=True)
    try:
        db.execute("BEGIN IMMEDIATE")
        if kind != "candidate" and not _latest(db, candidate, "candidate", candidate):
            raise ValueError("Save this candidate before adding evidence or applications")
        if kind == "application":
            revisions = _version_snapshot(db, candidate, record_id, record)
            refs = record.get("evidence_ids", [])
            if revisions is not None:
                if "evidence_ids" in record and set(refs) != revisions.keys():
                    raise ValueError(
                        "Changing evidence for a ready or sent package needs a new document version"
                    )
                record = {**record, "evidence_ids": list(revisions)}
            else:
                revisions = {}
                for ref in refs:
                    row = _latest(db, candidate, "evidence", ref)
                    item = json.loads(row[0]) if row else {}
                    if item.get("status") != "confirmed" or not item.get("shareable"):
                        raise ValueError(
                            f"Evidence {ref} must be confirmed and shareable for this candidate"
                        )
                    revisions[ref] = row[1]
            record = {**record, "evidence_revisions": revisions}
        cursor = db.execute(
            "INSERT INTO records(candidate, kind, id, payload) VALUES (?, ?, ?, ?)",
            (candidate, kind, record_id, json.dumps(record, ensure_ascii=False, allow_nan=False)),
        )
        db.commit()
        return {"id": record_id, "revision": cursor.lastrowid}
    finally:
        db.close()


def read_records(path, kind, candidate, record_id=None, *, history=False, usable=False):
    if kind not in KINDS:
        raise ValueError(f"Record kind must be one of {', '.join(KINDS)}")
    _identifier(candidate, "candidate_id")
    if record_id is not None:
        _identifier(record_id, "id")
    if history and record_id is None:
        raise ValueError("History requires a record ID")
    if usable and (kind != "evidence" or history):
        raise ValueError("Use --usable only with current evidence")
    db = _connect(path)
    try:
        rows = db.execute(
            """
            SELECT record.id, record.revision, record.saved_at, record.payload FROM records AS record
            WHERE record.candidate = ? AND record.kind = ?
              AND (? IS NULL OR record.id = ?)
              AND (? OR record.revision = (
                  SELECT MAX(newer.revision) FROM records AS newer
                  WHERE newer.candidate = record.candidate AND newer.kind = record.kind
                    AND newer.id = record.id
              ))
            ORDER BY record.revision DESC
            """,
            (candidate, kind, record_id, record_id, history),
        )
        records = []
        for item_id, revision, saved_at, payload in rows:
            item = json.loads(payload)
            if usable and (item["status"] != "confirmed" or not item["shareable"]):
                continue
            records.append(
                {"id": item_id, "revision": revision, "saved_at_utc": saved_at, "record": item}
            )
        return records
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Manage a local ResumeKit workspace.")
    parser.add_argument("--db", type=Path, default=Path("private/workspace.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    save = commands.add_parser("save", help="Add a record revision from a JSON file or stdin")
    save.add_argument("kind", choices=KINDS)
    save.add_argument("--input", required=True, help="UTF-8 JSON file, or - for stdin")
    show = commands.add_parser("show", help="Read records for one candidate")
    show.add_argument("kind", choices=KINDS)
    show.add_argument("--candidate", required=True)
    show.add_argument("--id")
    show.add_argument("--history", action="store_true")
    show.add_argument("--usable", action="store_true", help="Only confirmed, shareable evidence")
    layout = commands.add_parser("format", help="Recommend a document structure")
    layout.add_argument("--input", required=True, help="UTF-8 JSON file, or - for stdin")
    args = parser.parse_args()
    try:
        if args.command == "show":
            result = read_records(
                args.db,
                args.kind,
                args.candidate,
                args.id,
                history=args.history,
                usable=args.usable,
            )
        else:
            raw = (
                sys.stdin.read()
                if args.input == "-"
                else Path(args.input).read_text(encoding="utf-8")
            )
            data = json.loads(raw, object_pairs_hook=_reject_duplicates)
            result = (
                save_record(args.db, args.kind, data)
                if args.command == "save"
                else choose_format(data)
            )
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"Workspace error: {error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
