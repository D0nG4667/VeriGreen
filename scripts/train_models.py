"""Train dual-axis LightGBM + XGBoost models with anti-leakage SHAP and ablation export."""

from __future__ import annotations

from pathlib import Path

from verigreen_pipeline.ml.trainer import train_dual_axis_models


def main() -> None:
    report = train_dual_axis_models(root=Path.cwd())
    a1 = report["axis1_lightgbm"]["stratified_group_kfold"]
    a2 = report["axis2_xgboost"]["group_kfold"]
    print(f"[OK] Axis 1 LightGBM (StratifiedGroupKFold, n={a1['core_plus_external']['n_rows']}):")
    print(
        f"     Core ROC-AUC={a1['core_only']['roc_auc']:.4f} | "
        f"Enriched ROC-AUC={a1['core_plus_external']['roc_auc']:.4f} "
        f"(delta={a1['delta_roc_auc']:+.4f})"
    )
    print(
        f"     Core PR-AUC={a1['core_only']['pr_auc']:.4f} | "
        f"Enriched PR-AUC={a1['core_plus_external']['pr_auc']:.4f} "
        f"(delta={a1['delta_pr_auc']:+.4f}) | "
        f"Brier={a1['core_plus_external']['brier_score']:.4f}"
    )
    print(f"[OK] Axis 2 XGBoost (GroupKFold, n={a2['core_plus_external']['n_rows']}):")
    print(
        f"     Core RMSE={a2['core_only']['rmse']:.4f} | "
        f"Enriched RMSE={a2['core_plus_external']['rmse']:.4f} "
        f"(delta={a2['delta_rmse']:+.4f}) | "
        f"R2={a2['core_plus_external']['r2']:.4f}"
    )


if __name__ == "__main__":
    main()
