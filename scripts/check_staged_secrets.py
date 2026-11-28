"""Deterministic staged and tracked secret guard for VeriGreen.

Runs in Lefthook pre-commit (staged files) and CI (--all tracked/staged files)
with zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN_FILENAMES = frozenset(
    {
        ".env",
        ".env.local",
        ".env.production",
        ".env.development",
        "credentials.json",
        "id_rsa",
        "id_ed25519",
    }
)
FORBIDDEN_SUFFIXES = frozenset({".pem", ".key", ".p12", ".pfx"})
ALLOWED_ENV_TEMPLATES = frozenset({".env.example", ".env.template"})
SKIP_DIRS = frozenset({".git", ".venv", "node_modules", ".next", "scratch", "__pycache__"})
BINARY_SUFFIXES = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".pdf",
        ".xlsx",
        ".pptx",
        ".parquet",
        ".joblib",
        ".mp4",
        ".zip",
    }
)

SECRET_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key-block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("google-api-key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("openai-or-anthropic-key", re.compile(r"\bsk-(?:ant|proj)-[A-Za-z0-9_-]{20,}")),
    ("langsmith-key", re.compile(r"\blsv2_(?:pt|sk)_[A-Za-z0-9_]{16,}")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "hardcoded-postgres-password",
        re.compile(r"postgresql(?:\+[a-z]+)?://[^:\s]+:([^@\s${}]+)@[^/\s]+"),
    ),
)

SAFE_DB_PLACEHOLDERS = frozenset(
    {"verigreen_dev_pw", "change-me-in-env", "postgres", "password", "test", "example"}
)


def _run_git(args: list[str], root: Path) -> list[str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _collect_targets(root: Path, scan_all: bool) -> list[Path]:
    rel_paths = set(_run_git(["diff", "--cached", "--name-only", "--diff-filter=ACMR"], root))
    if scan_all:
        rel_paths.update(_run_git(["ls-files"], root))
    targets: list[Path] = []
    for rel in sorted(rel_paths):
        p = root / rel
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            targets.append(p)
    return targets


def scan_files(root: Path, scan_all: bool = False) -> list[str]:
    """Return list of secret-policy violation messages."""
    violations: list[str] = []
    for path in _collect_targets(root, scan_all=scan_all):
        rel = path.relative_to(root).as_posix()
        name = path.name
        if name in ALLOWED_ENV_TEMPLATES:
            continue
        if name in FORBIDDEN_FILENAMES or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            violations.append(f"Forbidden secret file tracked/staged: {rel}")
            continue
        if path.suffix.lower() in BINARY_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for rule_name, pattern in SECRET_RULES:
                match = pattern.search(line)
                if not match:
                    continue
                if rule_name == "hardcoded-postgres-password":
                    pw = match.group(1)
                    if pw in SAFE_DB_PLACEHOLDERS or "${" in pw:
                        continue
                violations.append(f"Potential secret ({rule_name}) in {rel}:{lineno}")
    return violations


def main() -> int:
    parser = argparse.ArgumentParser(description="Check staged or tracked files for secrets.")
    parser.add_argument("--all", action="store_true", help="Scan all git-tracked and staged files.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root.")
    args = parser.parse_args()

    violations = scan_files(args.root.resolve(), scan_all=args.all)
    if violations:
        print(f"SECRETS CHECK FAILED ({len(violations)} issues):")
        for item in violations:
            print(f"  - {item}")
        return 1
    print("SECRETS CHECK PASSED: 0 leaked credentials or secret files detected.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
