"""Check versioned/proposed files for obvious private paths and secret patterns.

This is a limited repository hygiene check, not a personal-data or secret audit.
"""

import json
import re
import subprocess
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]

    def git(*args):
        return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout

    paths = set(git("ls-files", "--cached", "--others", "--exclude-standard", "-z").split(b"\0"))
    staged = set(git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z").split(b"\0"))
    paths.discard(b"")
    problems = []
    patterns = {
        "machine-specific home path": re.compile(r"/(?:Users|home)/[A-Za-z0-9_.-]+/"),
        "possible GitHub token": re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
        "possible private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    }
    for raw_name in sorted(paths):
        name = raw_name.decode(errors="surrogateescape")
        path = Path(name)
        forbidden = {"private", "backups", ".venv", "node_modules", ".codex"}
        if (
            forbidden.intersection(path.parts)
            or path.parts[0] in {"output", "tmp"}
            or path.name == ".env"
            or path.name.startswith(".env.")
        ):
            problems.append((name, "private/configuration path is proposed for version control"))
        if re.search(r"\.(?:db|sqlite|sqlite3)(?:-(?:wal|shm|journal))?$", path.name, re.I):
            problems.append((name, "workspace database or SQLite sidecar"))
        if path.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"} and not name.startswith(
            "examples/"
        ):
            problems.append((name, "binary document/media outside fictional examples needs review"))
        full = root / path
        versions = []
        if raw_name in staged:
            versions.append(("staged", git("show", f":{name}")))
        if full.is_symlink():
            problems.append((name, "symlink needs review"))
        elif full.is_file():
            versions.append(("working tree", full.read_bytes()))
        for version, raw in versions:
            if raw.startswith(b"SQLite format 3\x00"):
                problems.append((name, f"SQLite database content in {version}"))
                continue
            try:
                content = raw.decode("utf-8")
            except UnicodeDecodeError:
                continue
            for label, pattern in patterns.items():
                if pattern.search(content):
                    problems.append((name, f"{label} in {version}"))
            if name.startswith("examples/") and path.name == "application.json":
                data = json.loads(content)
                if not isinstance(data, dict) or data.get("fictional") is not True:
                    problems.append((name, f"{version} example must be explicitly fictional"))
    for name, reason in problems:
        print(f"FAIL: {name}: {reason}")
    if problems:
        raise SystemExit(1)
    print(f"Checked {len(paths)} proposed/versioned files; no selected hygiene patterns found.")
    print("This check does not audit all personal data, secrets, history or remote artifacts.")


if __name__ == "__main__":
    main()
