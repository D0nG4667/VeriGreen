"""Conventional Commits validator for local commit-msg hooks and CI PR titles.

Usage:
    python scripts/check_commit_msg.py .git/COMMIT_EDITMSG
    python scripts/check_commit_msg.py --text "feat(domain): add z3 covenant gate"
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CONVENTIONAL_RE = re.compile(
    r"^(feat|fix|refactor|docs|style|test|perf|build|ci|chore|revert)"
    r"(\([a-z0-9._/-]+\))?(!)?: .{3,100}$"
)


def validate_subject(raw_message: str) -> tuple[bool, str]:
    """Validate the first non-comment line of a commit message or PR title."""
    lines = [
        line.strip()
        for line in raw_message.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not lines:
        return False, "Empty commit message."
    subject = lines[0]
    if subject.startswith("Merge ") or subject.startswith('Revert "'):
        return True, f"Allowed git control header: {subject}"
    if subject.endswith("."):
        return False, f"Commit subject must not end with a period: '{subject}'"
    if not CONVENTIONAL_RE.match(subject):
        return (
            False,
            "Invalid Conventional Commit header. Expected '<type>(<scope>): <summary>', "
            "e.g. 'feat(domain): add z3 policy covenant gate'. "
            f"Got: '{subject}'",
        )
    return True, f"Valid Conventional Commit: {subject}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Conventional Commits format.")
    parser.add_argument("message_file", nargs="?", type=Path, help="Path to commit message file.")
    parser.add_argument("--text", type=str, default=None, help="Raw subject string to validate.")
    args = parser.parse_args()

    if args.text is not None:
        raw = args.text
    elif args.message_file is not None:
        raw = args.message_file.read_text(encoding="utf-8", errors="replace")
    else:
        parser.error("Provide either a commit message file path or --text.")
        return 2

    ok, detail = validate_subject(raw)
    print(detail)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
