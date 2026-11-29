"""Static structural contracts for executed VeriGreen CRISP-DM Jupyter notebooks."""

from __future__ import annotations

from pathlib import Path

import nbformat
import pytest

from verigreen_domain import TEAM_AUTHORS

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_FILES = (
    "01_business_understanding.ipynb",
    "02_data_understanding_eda.ipynb",
    "03_data_preparation_external_enrichment.ipynb",
    "04_modeling_dual_axis_shap.ipynb",
    "05_evaluation_ablation_calibration.ipynb",
    "06_deployment_impact_simulation.ipynb",
)


@pytest.mark.parametrize("filename", NOTEBOOK_FILES)
def test_notebook_structural_and_execution_contract(filename: str) -> None:
    """Validate nbformat schema, author stamping, charts, asserts, and clean execution outputs."""
    nb_path = ROOT / "notebooks" / filename
    assert nb_path.is_file()

    nb = nbformat.read(str(nb_path), as_version=4)
    nbformat.validate(nb)

    assert nb.metadata.get("author") == TEAM_AUTHORS
    assert len(nb.cells) >= 12

    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    md_text = "\n".join(c.source for c in nb.cells if c.cell_type == "markdown")
    assert "## Limitations" in md_text
    assert "\u2014" not in md_text

    png_count = 0
    assert_lines = 0
    for cell in code_cells:
        assert "\u2014" not in cell.source
        assert cell.get("execution_count") is not None
        assert_lines += sum(
            1 for line in cell.source.splitlines() if line.lstrip().startswith("assert ")
        )
        for out in cell.get("outputs", []):
            assert out.get("output_type") != "error"
            data = out.get("data", {})
            if isinstance(data, dict) and "image/png" in data:
                png_count += 1

    assert assert_lines >= 3
    assert png_count >= 2
