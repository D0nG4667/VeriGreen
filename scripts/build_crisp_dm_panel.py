"""CLI entrypoint to build Polars Medallion Silver/Gold tables and quality report."""

from __future__ import annotations

import json
from pathlib import Path

from verigreen_pipeline.data.gold import build_medallion_gold


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    report = build_medallion_gold(root)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
