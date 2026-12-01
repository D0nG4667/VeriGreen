"""Pre-commit deliverable hygiene, palette SSOT, anti-AI prose, and author metadata audit.

Run before every commit:
    uv run python scripts/audit_deliverables.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

EXPECTED_AUTHOR = "Gabriel Okundaye, David Somenu, Nurudeen Akosile"

ROOT_DOC_CANDIDATES = (
    "README.md",
    "AGENTS.md",
    "PRD.md",
    "BRAND_GUIDELINES.md",
    "lefthook.yml",
    "commitlint.config.mjs",
    ".gitleaksignore",
)
TEXT_SCAN_DIRS = (
    "apps",
    "packages",
    "backend",
    "frontend/src",
    "src",
    "app",
    "scripts",
    "docs",
    "reports",
    "dashboard",
    "notebooks",
    ".agents/rules",
    ".agents/skills/verigreen-medallion-ssot",
    ".agents/skills/verigreen-ml-skeptic-z3-ledger",
    ".agents/skills/verigreen-executive-reporting-voice",
    ".agents/skills/verigreen-streamlit-qa-gate",
    ".github",
)
SKIP_DIRS = frozenset(
    {
        "__pycache__",
        ".venv",
        "node_modules",
        ".next",
        ".git",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
    }
)
TEXT_SUFFIXES = frozenset(
    {
        ".py",
        ".md",
        ".html",
        ".svg",
        ".ipynb",
        ".toml",
        ".ts",
        ".tsx",
        ".mjs",
        ".css",
        ".sql",
        ".yaml",
        ".yml",
    }
)
OFFICE_SUFFIXES = frozenset({".xlsx", ".pptx"})

HEX_OR_RGB_RE = re.compile(r"#[0-9A-Fa-f]{6}\b|RGBColor\(0x")

# Executive prose and repository-originality guardrails
CLICHE_PHRASES = (
    "balance sheet crisis",
    "gaap revenue",
    "@st.fragment",
    "grounded (realistic)",
    "brief baseline parity",
    "submission vault",
    "lineage charter",
    "scqa synthesis",
    "forensic verdict",
    "delve into",
    "in today's rapidly evolving",
    "serves as a testament",
    "game-changer",
    "unlock seamless",
    "bq1",
    "bq2",
    "bq3",
    "bq4",
    "bq5",
    "bq6",
)

EXTERNAL_HACKATHON_PHRASES = (
    "hackathon winner",
    "hackathon winners",
    "winner-parity",
    "previous hackathon",
    "other hackathon",
    "derived from top hackathon",
)

PROSE_TARGET_SUFFIXES = frozenset({".md", ".html", ".ipynb"})
PROSE_ROOT_FILES = (
    "README.md",
    "dashboard/index.html",
    "docs/PROPOSAL.md",
    "docs/IMPACT_ASSESSMENT.md",
    "docs/ACCURACY_REPORT.md",
    "docs/MODEL_EVALUATION_REPORT.md",
)


def _should_skip(path: Path) -> bool:
    return any(part in SKIP_DIRS for part in path.parts)


def _notebook_human_text(path: Path) -> str:
    """Extract notebook Markdown, code, and text outputs while skipping binary image blobs."""
    raw = path.read_text(encoding="utf-8", errors="ignore")
    try:
        nb_data = json.loads(raw)
    except json.JSONDecodeError:
        return raw

    chunks: list[str] = []
    meta = nb_data.get("metadata", {})
    if isinstance(meta, dict) and meta.get("author"):
        chunks.append(str(meta["author"]))

    for cell in nb_data.get("cells", []):
        if not isinstance(cell, dict):
            continue
        src = cell.get("source", "")
        chunks.append("".join(src) if isinstance(src, list) else str(src))
        for out in cell.get("outputs", []):
            if not isinstance(out, dict):
                continue
            text = out.get("text")
            if text is not None:
                chunks.append("".join(text) if isinstance(text, list) else str(text))
            data = out.get("data")
            if isinstance(data, dict):
                for mime, val in data.items():
                    if str(mime).startswith("image/"):
                        continue
                    chunks.append("".join(val) if isinstance(val, list) else str(val))
    return "\n".join(chunks)


def _read_human_text(path: Path) -> str:
    """Read human-facing text for a file, decoding notebooks without base64 images."""
    if path.suffix.lower() == ".ipynb":
        return _notebook_human_text(path)
    return path.read_text(encoding="utf-8", errors="ignore")


def _check_em_dashes(root: Path) -> list[str]:
    """Fail if any text source, doc, SVG, notebook, or Office XML contains an em-dash."""
    hits: list[str] = []
    candidates: list[Path] = []
    for rel_file in ROOT_DOC_CANDIDATES:
        candidate = root / rel_file
        if candidate.is_file():
            candidates.append(candidate)

    for rel_dir in TEXT_SCAN_DIRS:
        base = root / rel_dir
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if _should_skip(p) or not p.is_file():
                continue
            suffix = p.suffix.lower()
            if suffix in TEXT_SUFFIXES:
                candidates.append(p)
            elif suffix in OFFICE_SUFFIXES:
                with zipfile.ZipFile(p, "r") as zf:
                    for member in zf.namelist():
                        if member.endswith(".xml"):
                            xml_txt = zf.read(member).decode("utf-8", errors="ignore")
                            if "\u2014" in xml_txt:
                                hits.append(f"Em-dash in {p.relative_to(root)}::{member}")

    for p in candidates:
        if "\u2014" in _read_human_text(p):
            hits.append(f"Em-dash in {p.relative_to(root)}")
    return hits


def _check_palette_centralization(root: Path) -> list[str]:
    """Fail if any Python module under apps/, packages/, backend/, src/, or app/ hardcodes colors outside theme.py."""
    hits: list[str] = []
    for rel_dir in ("apps", "packages", "backend", "src", "app"):
        base = root / rel_dir
        if not base.exists():
            continue
        for p in base.rglob("*.py"):
            if _should_skip(p) or p.name == "theme.py":
                continue
            for lineno, line in enumerate(
                p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1
            ):
                if HEX_OR_RGB_RE.search(line):
                    hits.append(
                        f"Hardcoded color in {p.relative_to(root)}:{lineno}: {line.strip()}"
                    )
    return hits


def _check_executive_prose(root: Path) -> list[str]:
    """Fail if executive reports, README, notebook, HTML simulator, or PPTX contain flagged cliches."""
    hits: list[str] = []
    targets: list[Path] = []
    for rel in PROSE_ROOT_FILES:
        p = root / rel
        if p.is_file():
            targets.append(p)

    for rel_dir in ("reports", "notebooks"):
        base = root / rel_dir
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if _should_skip(p) or not p.is_file():
                continue
            if p.suffix.lower() in PROSE_TARGET_SUFFIXES:
                targets.append(p)
            elif p.suffix.lower() == ".pptx":
                with zipfile.ZipFile(p, "r") as zf:
                    joined = "\n".join(
                        zf.read(m).decode("utf-8", errors="ignore")
                        for m in zf.namelist()
                        if m.endswith(".xml")
                    ).lower()
                for phrase in CLICHE_PHRASES:
                    if phrase in joined:
                        hits.append(f"Flagged prose '{phrase}' in {p.relative_to(root)}")

    for p in targets:
        text_low = _read_human_text(p).lower()
        for phrase in CLICHE_PHRASES:
            if phrase in text_low:
                hits.append(f"Flagged prose '{phrase}' in {p.relative_to(root)}")
    return hits


def _check_deliverable_metadata(root: Path, author: str) -> list[str]:
    """Verify native author metadata across every generated PDF, XLSX, PPTX, HTML, and IPYNB."""
    hits: list[str] = []
    reports_dir = root / "reports"
    if reports_dir.exists():
        for pdf in sorted(reports_dir.glob("*.pdf")):
            raw = pdf.read_bytes()
            if f"/Author ({author})".encode("latin-1", errors="ignore") not in raw:
                hits.append(f"Missing /Author ({author}) in {pdf.relative_to(root)}")
        for office in sorted([*reports_dir.glob("*.xlsx"), *reports_dir.glob("*.pptx")]):
            with zipfile.ZipFile(office, "r") as zf:
                core_xml = (
                    zf.read("docProps/core.xml").decode("utf-8", errors="ignore")
                    if "docProps/core.xml" in zf.namelist()
                    else ""
                )
            if author not in core_xml:
                hits.append(f"Missing dc:creator '{author}' in {office.relative_to(root)}")
            for stale in ("openpyxl", "Steve Canny", "python-pptx"):
                if stale in core_xml:
                    hits.append(f"Stale creator '{stale}' in {office.relative_to(root)}")

    sim_html = root / "dashboard" / "index.html"
    if sim_html.is_file():
        html_txt = sim_html.read_text(encoding="utf-8", errors="ignore")
        if f'name="author" content="{author}"' not in html_txt:
            hits.append(f"Missing <meta name='author'> in {sim_html.relative_to(root)}")

    notebooks_dir = root / "notebooks"
    if notebooks_dir.exists():
        for nb_path in sorted(notebooks_dir.glob("*.ipynb")):
            try:
                nb_data = json.loads(nb_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                hits.append(f"Invalid JSON in {nb_path.relative_to(root)}")
                continue
            meta = nb_data.get("metadata", {})
            nb_author = str(meta.get("author", ""))
            if author not in nb_author:
                hits.append(f"Missing metadata.author '{author}' in {nb_path.relative_to(root)}")

    return hits


def _check_external_hackathon_references(root: Path) -> list[str]:
    """Fail if any tracked file or Office artifact references other hackathons or winners."""
    hits: list[str] = []
    candidates: list[Path] = []
    for rel_file in ROOT_DOC_CANDIDATES:
        candidate = root / rel_file
        if candidate.is_file():
            candidates.append(candidate)

    for rel_dir in (*TEXT_SCAN_DIRS, "tests"):
        base = root / rel_dir
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if _should_skip(p) or not p.is_file() or p.name == "audit_deliverables.py":
                continue
            suffix = p.suffix.lower()
            if suffix in TEXT_SUFFIXES:
                candidates.append(p)
            elif suffix in OFFICE_SUFFIXES:
                with zipfile.ZipFile(p, "r") as zf:
                    joined = "\n".join(
                        zf.read(m).decode("utf-8", errors="ignore")
                        for m in zf.namelist()
                        if m.endswith(".xml")
                    ).lower()
                for phrase in EXTERNAL_HACKATHON_PHRASES:
                    if phrase in joined:
                        hits.append(f"External hackathon ref '{phrase}' in {p.relative_to(root)}")

    for p in candidates:
        text_low = _read_human_text(p).lower()
        for phrase in EXTERNAL_HACKATHON_PHRASES:
            if phrase in text_low:
                hits.append(f"External hackathon ref '{phrase}' in {p.relative_to(root)}")
    return hits


def _check_duplicate_authors(root: Path, author: str) -> list[str]:
    """Fail if any tracked doc or deliverable contains a duplicated author string."""
    hits: list[str] = []
    candidates: list[Path] = []
    for rel_file in ROOT_DOC_CANDIDATES:
        candidate = root / rel_file
        if candidate.is_file():
            candidates.append(candidate)
    for rel_dir in TEXT_SCAN_DIRS:
        base = root / rel_dir
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if _should_skip(p) or not p.is_file() or p.name == "audit_deliverables.py":
                continue
            if p.suffix.lower() in TEXT_SUFFIXES:
                candidates.append(p)

    dup_marker = f"{author}, {author}"
    partial_dup = f"{author}, David Somenu"
    for p in candidates:
        txt = _read_human_text(p)
        if "Akosile, David Somenu" in txt or dup_marker in txt or partial_dup in txt:
            hits.append(f"Duplicate author string in {p.relative_to(root)}")
    return hits


def run_audit(root: Path, author: str = EXPECTED_AUTHOR) -> list[str]:
    """Execute all VeriGreen hygiene checks and return a list of violation messages."""
    violations: list[str] = []
    violations.extend(_check_em_dashes(root))
    violations.extend(_check_palette_centralization(root))
    violations.extend(_check_executive_prose(root))
    violations.extend(_check_external_hackathon_references(root))
    violations.extend(_check_deliverable_metadata(root, author))
    violations.extend(_check_duplicate_authors(root, author))
    return violations


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit VeriGreen deliverables and source hygiene.")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root directory.")
    parser.add_argument(
        "--author", type=str, default=EXPECTED_AUTHOR, help="Expected author metadata."
    )
    args = parser.parse_args()

    violations = run_audit(args.root.resolve(), author=args.author)
    if violations:
        print(f"AUDIT FAILED ({len(violations)} issues):")
        for item in violations:
            print(f"  - {item}")
        return 1
    print(
        "AUDIT PASSED: 0 em-dashes, 0 hardcoded hex leaks, 0 flagged cliches, 0 external hackathon refs, verified author metadata."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
