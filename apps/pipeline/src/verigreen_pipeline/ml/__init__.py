"""VeriGreen Dual-Axis ML Training, Anti-Leakage SHAP, and Core-vs-Enriched Ablation."""

from __future__ import annotations

from verigreen_pipeline.ml.features import (
    AXIS1_ALL_FEATURES,
    AXIS1_CORE_FEATURES,
    AXIS1_EXTERNAL_FEATURES,
    AXIS1_FORBIDDEN_LEAKAGE_COLS,
    AXIS2_ALL_FEATURES,
    AXIS2_CAUSAL_ALL_FEATURES,
    AXIS2_CAUSAL_CORE_FEATURES,
    AXIS2_CAUSAL_LAG_FEATURES,
    AXIS2_CORE_FEATURES,
    AXIS2_EXTERNAL_FEATURES,
    AXIS2_FORBIDDEN_LEAKAGE_COLS,
    FEATURE_DISPLAY_NAMES,
    assert_no_target_leakage,
)
from verigreen_pipeline.ml.trainer import train_dual_axis_models

__all__ = [
    "AXIS1_ALL_FEATURES",
    "AXIS1_CORE_FEATURES",
    "AXIS1_EXTERNAL_FEATURES",
    "AXIS1_FORBIDDEN_LEAKAGE_COLS",
    "AXIS2_ALL_FEATURES",
    "AXIS2_CAUSAL_ALL_FEATURES",
    "AXIS2_CAUSAL_CORE_FEATURES",
    "AXIS2_CAUSAL_LAG_FEATURES",
    "AXIS2_CORE_FEATURES",
    "AXIS2_EXTERNAL_FEATURES",
    "AXIS2_FORBIDDEN_LEAKAGE_COLS",
    "FEATURE_DISPLAY_NAMES",
    "assert_no_target_leakage",
    "train_dual_axis_models",
]
