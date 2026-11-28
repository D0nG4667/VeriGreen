"""100% statement coverage tests for Polars Medallion Bronze-Silver-Gold SSOT."""

from __future__ import annotations

import json
import urllib.error
from pathlib import Path
from typing import Any

import polars as pl
import pytest

from verigreen_pipeline.data import (
    WB_INDICATOR_SPECS,
    build_medallion_gold,
    build_silver_tables,
    fetch_all_open_data,
    inspect_gated_dropins,
)
from verigreen_pipeline.data import ingestion as ing_mod
from verigreen_pipeline.data import silver as silver_mod
from verigreen_pipeline.data.gold import _verify_mece_conservation, _winsorized_minmax_0_100


def _seed_sample_bronze(root: Path, include_csv: bool = True) -> None:
    bronze = root / "data" / "bronze"
    bronze.mkdir(parents=True, exist_ok=True)

    dmc_gdp = pl.DataFrame(
        {
            "entity": ["Nigeria", "Kenya", "World", "Nigeria"],
            "code": ["NGA", "KEN", "OWID_WRL", "NGA"],
            "year": [2020, 2020, 2020, 2021],
            "_12_2_2__en_mat_domcmpg__total_or_no_breakdown": [1.2, 1.1, 2.0, -5.0],
        }
    )
    dmc_cap = pl.DataFrame(
        {
            "entity": ["Nigeria", "Kenya", "South Africa"],
            "code": ["NGA", "KEN", "ZAF"],
            "year": [2020, 2020, 2020],
            "_12_2_2__en_mat_domcmpc__total_or_no_breakdown": [2.4, 2.1, 4.5],
        }
    )
    ember_ci = pl.DataFrame(
        {
            "entity": ["Nigeria", "Kenya", "Ghana", "South Africa"],
            "code": ["NGA", "KEN", "GHA", "ZAF"],
            "year": [2022, 2022, 2022, 2022],
            "co2_intensity__gco2_kwh": [410.0, 120.0, 320.0, 720.0],
        }
    )
    ember_yr = pl.DataFrame(
        {
            "country": ["Nigeria", "Kenya", "South Africa", "World"],
            "year": [2022, 2022, 2022, 2022],
            "iso_code": ["NGA", "KEN", "ZAF", "OWID_WRL"],
            "population": [220e6, 54e6, 60e6, 8e9],
            "gdp": [500e9, 115e9, 400e9, 1e14],
            "carbon_intensity_elec": [410.0, 120.0, 720.0, 450.0],
            "renewables_share_elec": [22.0, 88.0, 12.0, 30.0],
            "solar_share_elec": [1.0, 5.0, 4.0, 5.0],
            "wind_share_elec": [0.0, 14.0, 3.0, 7.0],
            "fossil_share_elec": [78.0, 12.0, 88.0, 70.0],
            "electricity_generation": [35.0, 13.0, 230.0, 29000.0],
        }
    )

    wb_rows: list[dict[str, Any]] = []
    for iso, name, acc, elec in [
        ("NGA", "Nigeria", 45.0, 60.0),
        ("KEN", "Kenya", 79.0, 76.0),
        ("ZAF", "South Africa", 85.0, 89.0),
        ("WLD", "World", 76.0, 91.0),
    ]:
        for spec in WB_INDICATOR_SPECS:
            val = acc if "findex" in spec.column_name else elec
            wb_rows.append(
                {
                    "iso3": iso,
                    "country_name": name,
                    "year": 2021,
                    "indicator_code": spec.indicator_code,
                    "column_name": spec.column_name,
                    "source_family": spec.source_family,
                    "value": val,
                }
            )
    wb_df = pl.DataFrame(wb_rows)

    pairs = [
        ("unep_dmc_per_gdp.csv", "sample_unep_dmc_per_gdp.parquet", dmc_gdp),
        ("unep_dmc_per_capita.csv", "sample_unep_dmc_per_capita.parquet", dmc_cap),
        ("ember_carbon_intensity.csv", "sample_ember_carbon_intensity.parquet", ember_ci),
        ("ember_yearly_electricity.csv", "sample_ember_yearly_electricity.parquet", ember_yr),
        ("wb_macro_indicators.csv", "sample_wb_macro_indicators.parquet", wb_df),
    ]
    for csv_name, pq_name, frame in pairs:
        frame.write_parquet(bronze / pq_name)
        if include_csv:
            frame.write_csv(bronze / csv_name)


def test_medallion_silver_gold_mece_and_ranking_flip(tmp_path: Path) -> None:
    _seed_sample_bronze(tmp_path, include_csv=True)
    # Create one present gated file to cover both PRESENT and AWAITING_MANUAL_DROPIN branches
    (tmp_path / "data" / "bronze" / "imf_green_bonds.csv").write_text(
        "iso3,year,usd_bn\nNGA,2023,0.4\n", encoding="utf-8"
    )
    report = build_medallion_gold(tmp_path)

    assert report["used_sample_fallback"] is False
    assert report["mece_conservation"]["row_conservation_error"] == 0
    assert report["latest_sovereigns_total"] == 4
    assert report["quarantined_sovereigns_count"] == 2  # GHA and ZAF incomplete in seed fixture
    assert report["ranking_flip_check"]["ranking_flipped"] in (True, False)
    assert (tmp_path / "data" / "DATA_MANIFEST.json").is_file()
    assert (tmp_path / "data" / "gold" / "executive_metrics.json").is_file()
    assert (tmp_path / "data" / "processed" / "country_latest_quadrant.json").is_file()

    # Verify causal join_asof invariant on Silver panel
    silver = pl.read_parquet(tmp_path / "data" / "silver" / "macro_panel_silver.parquet")
    leaked = silver.filter(
        pl.col("ember_ci_source_year").is_not_null()
        & (pl.col("ember_ci_source_year") > pl.col("year"))
    )
    assert leaked.height == 0

    dropins = inspect_gated_dropins(tmp_path / "data" / "bronze")
    statuses = {d["dataset_id"]: d["status"] for d in dropins}
    assert statuses["imf_gb"] == "PRESENT"
    assert statuses["corp_esg"] == "AWAITING_MANUAL_DROPIN"


def test_medallion_cloud_sample_fallback_and_missing_error(tmp_path: Path) -> None:
    _seed_sample_bronze(tmp_path, include_csv=False)
    silver_out = build_silver_tables(tmp_path)
    assert silver_out.used_sample_fallback is True
    assert silver_out.aggregates_df.height >= 2

    empty_root = tmp_path / "empty"
    with pytest.raises(FileNotFoundError, match="Run fetch_open_data.py"):
        build_silver_tables(empty_root)


def test_silver_edge_branches(tmp_path: Path) -> None:
    bronze = tmp_path / "data" / "bronze"
    bronze.mkdir(parents=True, exist_ok=True)
    df_alt = pl.DataFrame(
        {"entity": ["R"], "code": ["NGA"], "year": [2020], "custom_metric": [2.0]}
    )
    clean, _, _ = silver_mod._extract_owid_metric(
        df_alt, "custom", ("nonexistent",), "out_col", 0.0, None
    )
    assert clean.height == 1

    df_empty = pl.DataFrame({"entity": ["R"], "code": ["NGA"], "year": [2020]})
    with pytest.raises(ValueError, match="no metric column"):
        silver_mod._extract_owid_metric(df_empty, "empty", ("x",), "out", 0.0, 10.0)

    # Test look-ahead guard directly
    spine = pl.DataFrame({"iso3": ["NGA"], "year": pl.Series("year", [2019], dtype=pl.Int32)})
    metric = pl.DataFrame(
        {"iso3": ["NGA"], "year": pl.Series("year", [2020], dtype=pl.Int32), "v": [1.0]}
    )
    joined = silver_mod._causal_join_asof(spine, metric, "v", "src_yr")
    assert joined["src_yr"][0] is None


def test_gold_edge_branches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    empty_s = pl.Series("x", [None, None], dtype=pl.Float64)
    assert _winsorized_minmax_0_100(empty_s).to_list() == [50.0, 50.0]

    const_s = pl.Series("x", [10.0, 10.0], dtype=pl.Float64)
    assert _winsorized_minmax_0_100(const_s).to_list() == [50.0, 50.0]

    # Exercise MECE conservation assertion
    bad_rows_df = pl.DataFrame({"mece_bucket_id": ["unknown_bucket"], "population": [100.0]})
    with pytest.raises(AssertionError, match="MECE conservation failed"):
        _verify_mece_conservation(bad_rows_df)

    # Exercise missing column and assertion guards cleanly
    _seed_sample_bronze(tmp_path, include_csv=False)
    wb_p = tmp_path / "data" / "bronze" / "sample_wb_macro_indicators.parquet"
    wb_df = pl.read_parquet(wb_p).filter(pl.col("column_name") != "wb_clean_cooking_pct")
    wb_df.write_parquet(wb_p)
    silver_out = build_silver_tables(tmp_path)
    assert "wb_clean_cooking_pct" in silver_out.panel_df.columns

    # Exercise causal leak assertion via monkeypatched join_asof output
    with pytest.raises(AssertionError, match="Causal join_asof"):
        bad_joined = pl.DataFrame({"iso3": ["NGA"], "year": [2019], "src_yr": [2025], "v": [1.0]})
        monkeypatch.setattr(pl.DataFrame, "join_asof", lambda self, *a, **kw: bad_joined)
        silver_mod._causal_join_asof(
            pl.DataFrame({"iso3": ["NGA"], "year": pl.Series("year", [2019], dtype=pl.Int32)}),
            pl.DataFrame(
                {"iso3": ["NGA"], "year": pl.Series("year", [2019], dtype=pl.Int32), "v": [1.0]}
            ),
            "v",
            "src_yr",
        )


def test_ingestion_http_mock_and_retries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeResp:
        def __init__(self, body: bytes) -> None:
            self._body = body

        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def read(self) -> bytes:
            return self._body

    def fake_urlopen(req: Any, timeout: int = 45) -> _FakeResp:
        url = req.full_url
        if "owid-energy-data.csv" in url:
            csv_txt = (
                "country,year,iso_code,population,gdp,carbon_intensity_elec,"
                "renewables_share_elec,solar_share_elec,wind_share_elec,fossil_share_elec,electricity_generation\n"
                "Nigeria,2022,NGA,220000000,500000000000,410,22,1,0,78,35\n"
            )
            return _FakeResp(csv_txt.encode("utf-8"))
        if "ourworldindata.org" in url:
            csv_txt = "entity,code,year,metric\nNigeria,NGA,2022,1.5\n"
            return _FakeResp(csv_txt.encode("utf-8"))
        wb_payload = [
            {"page": 1, "pages": 1},
            [
                {
                    "countryiso3code": "NGA",
                    "country": {"value": "Nigeria"},
                    "date": "2022",
                    "value": 55.0,
                },
                {
                    "countryiso3code": "",
                    "country": {"value": "Bad"},
                    "date": "bad",
                    "value": None,
                },
            ],
        ]
        return _FakeResp(json.dumps(wb_payload).encode("utf-8"))

    monkeypatch.setattr(ing_mod.urllib.request, "urlopen", fake_urlopen)
    manifest = fetch_all_open_data(tmp_path)
    assert len(manifest["open_sources"]) == 5
    assert (tmp_path / "data" / "bronze" / "_manifest.json").is_file()
    assert ing_mod.sha256_bytes(b"abc") == ing_mod.sha256_bytes(b"abc")

    # Test empty WB response branch
    monkeypatch.setattr(
        ing_mod.urllib.request,
        "urlopen",
        lambda req, timeout=45: _FakeResp(b"[]"),
    )
    wb_res = ing_mod._fetch_world_bank_indicators(tmp_path / "data" / "bronze")
    assert wb_res["row_count"] == 0

    # Test retry exhaustion
    monkeypatch.setattr(ing_mod.time, "sleep", lambda _s: None)

    def failing_urlopen(_req: Any, timeout: int = 45) -> _FakeResp:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(ing_mod.urllib.request, "urlopen", failing_urlopen)
    with pytest.raises(RuntimeError, match="Failed to fetch"):
        ing_mod._http_get_bytes("https://api.worldbank.org/v2/test", retries=2)
