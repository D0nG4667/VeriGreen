"""CLI entrypoint to fetch allowlisted open SDG 12 and macro inclusion datasets."""

from __future__ import annotations

import json
from pathlib import Path

from verigreen_pipeline.data.ingestion import fetch_all_open_data


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    manifest = fetch_all_open_data(root)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
