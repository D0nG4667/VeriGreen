"""Build all VeriGreen executive PDFs, charts, deck, workbook, and HTML simulator."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from verigreen_pipeline.reporting import build_all_deliverables


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    use_browser = "--no-browser" not in sys.argv[1:]
    artifacts = build_all_deliverables(root, use_browser=use_browser)
    summary = {key: str(path.relative_to(root)) for key, path in sorted(artifacts.items())}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
