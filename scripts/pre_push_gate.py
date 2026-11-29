"""Scaled Trunk-Based Development (TBD) pre-push verification gate.

Runs fast, non-bypassable checks before pushing to remote:
1. Tracked/staged secret guard (scripts/check_staged_secrets.py --all)
2. Deliverable hygiene & em-dash guard (scripts/audit_deliverables.py)
3. Workspace Python lint, domain strict mypy, and grader calibration (when scaffolded)
4. Frontend TypeScript check (when apps/web/package.json exists)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def _run_step(label: str, cmd: list[str], cwd: Path) -> bool:
    print(f"[pre-push] {label}: {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=cwd, check=False)
    if proc.returncode != 0:
        print(f"[pre-push] FAILED: {label} (exit {proc.returncode})")
        return False
    return True


def _current_branch(cwd: Path) -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run VeriGreen pre-push quality gate.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root.")
    parser.add_argument(
        "--strict-branch",
        action="store_true",
        help="Reject direct pushes to main (for team PR-only mode).",
    )
    args = parser.parse_args()
    root = args.root.resolve()

    branch = _current_branch(root)
    if branch == "main":
        if args.strict_branch:
            print("[pre-push] BLOCKED: --strict-branch forbids direct pushes to main.")
            return 1
        print(
            "[pre-push] Note: pushing on 'main' (Scaled TBD recommends short-lived branches for PRs)."
        )

    py = sys.executable
    steps: list[tuple[str, list[str]]] = [
        ("Secrets Guard", [py, "scripts/check_staged_secrets.py", "--all"]),
        ("Deliverable Audit", [py, "scripts/audit_deliverables.py"]),
    ]

    uv_bin = shutil.which("uv")
    pnpm_bin = shutil.which("pnpm")

    if (root / "pyproject.toml").is_file() and uv_bin:
        steps.append(("Ruff Check", [uv_bin, "run", "ruff", "check", "."]))
        if (root / "packages" / "verigreen-domain" / "src").is_dir():
            steps.append(
                (
                    "Strict Domain Mypy",
                    [uv_bin, "run", "mypy", "--strict", "packages/verigreen-domain/src"],
                )
            )
        if (root / "tests" / "eval_grader_calibration.py").is_file():
            steps.append(
                (
                    "Grader Calibration",
                    [uv_bin, "run", "pytest", "tests/eval_grader_calibration.py", "-v"],
                )
            )

    if (root / ".markdownlint-cli2.jsonc").is_file() and pnpm_bin:
        steps.append(("Markdown Lint", [pnpm_bin, "run", "md:lint"]))

    if (root / "apps" / "web" / "package.json").is_file() and pnpm_bin:
        steps.append(("Web Typecheck", [pnpm_bin, "--dir", "apps/web", "tsc", "--noEmit"]))

    for label, cmd in steps:
        if not _run_step(label, cmd, root):
            return 1

    print("[pre-push] ALL GATES PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
