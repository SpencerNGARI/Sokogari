"""Days-to-sale regression demo (METHODOLOGY ONLY - data is SIMULATED).

Target: days_to_sale of sold units in marts.fct_yard_unit_economics. Compares a median baseline,
Ridge and XGBoost, logs to local MLflow (artifacts/mlflow) and writes artifacts/days_to_sale_summary.md.

Caveats: all outcomes are simulated, so no real-world lift or causal claim is made. The split is
random/stratified by route, not time-based, because units sold late are only observed if they sold
before the as-of date (right-censoring would bias a time split). gross_margin_pct and fx_gain_loss_kes
are only known at/after sale; they are included because the brief asks for them, and would be leakage
in a real pre-sale prediction.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import mlflow
import numpy as np
import pandas as pd
import shap
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

import ml_common as M

NUM = ["engine_cc", "mfg_year", "crsp_kes", "landed_cost_kes", "gross_margin_pct", "fx_gain_loss_kes"]
CAT = ["acq_mode", "fuel", "transmission", "body_type"]


def main() -> None:
    df = M.query("""
        select u.acq_id, u.acq_mode, u.mfg_year, u.landed_cost_kes, u.gross_margin_pct, u.fx_gain_loss_kes,
               u.days_to_sale, v.engine_cc, v.fuel, v.transmission, v.body_type, v.crsp_kes
        from marts.fct_yard_unit_economics u
        join staging.stg_kra_crsp_vehicles v using (vehicle_id)
        where u.is_sold
        order by u.acq_id""")
    X, y = df[NUM + CAT], df["days_to_sale"].astype(float)
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=M.SEED, stratify=df["acq_mode"])
    print(f"[SIMULATED DATA] days_to_sale: n={len(df)} train={len(Xtr)} test={len(Xte)}")

    models = {
        "median_baseline": Pipeline([("p", M.preprocessor(NUM, CAT, True)), ("m", DummyRegressor(strategy="median"))]),
        "ridge": Pipeline([("p", M.preprocessor(NUM, CAT, True)), ("m", Ridge(alpha=10.0))]),
        "xgboost": Pipeline([("p", M.preprocessor(NUM, CAT, False)),
                             ("m", XGBRegressor(n_estimators=300, max_depth=3, learning_rate=0.05, subsample=0.8,
                                                colsample_bytree=0.8, random_state=M.SEED, n_jobs=1))]),
    }
    M.setup_mlflow("sokogari_days_to_sale")
    rows, shap_top = [], None
    for name, pipe in models.items():
        with mlflow.start_run(run_name=name):
            mlflow.set_tags({"data": "SIMULATED", "claim": "methodology demo only; no real-world lift or causality"})
            mlflow.log_params({"model": name, "n_train": len(Xtr), "n_test": len(Xte), "seed": M.SEED,
                               "split": "random stratified by acq_mode (75/25)",
                               "features": ",".join(NUM + CAT)})
            pipe.fit(Xtr, ytr)
            pred = pipe.predict(Xte)
            met = {"mae": mean_absolute_error(yte, pred), "rmse": float(np.sqrt(mean_squared_error(yte, pred))),
                   "r2": r2_score(yte, pred)}
            mlflow.log_metrics(met)
            rows.append({"model": name, **met})
            if name == "xgboost":
                prep, est = pipe.named_steps["p"], pipe.named_steps["m"]
                names, groups = M.group_names(prep, NUM, CAT)
                Xt = prep.transform(Xte)
                sv = shap.TreeExplainer(est).shap_values(Xt)
                shap_top = M.shap_by_feature(sv, groups)
                M.shap_summary_plot(sv, Xt, names, M.ARTIFACTS / "days_to_sale_shap_summary.png",
                                    "XGBoost days_to_sale - SHAP (SIMULATED data)")
                M.importance_bar(shap_top, M.ARTIFACTS / "days_to_sale_feature_importance.png",
                                 "Days-to-sale: top drivers")
                mlflow.log_artifact(str(M.ARTIFACTS / "days_to_sale_shap_summary.png"))
                mlflow.log_artifact(str(M.ARTIFACTS / "days_to_sale_feature_importance.png"))
                mlflow.log_dict(shap_top.round(4).to_dict(), "shap_mean_abs_by_feature.json")

    res = pd.DataFrame(rows)
    top = shap_top.head(5)
    md = [
        "# Days-to-sale model summary", "", M.CAVEAT, "",
        f"- Sold units: {len(df)} (train {len(Xtr)} / test {len(Xte)}), random split stratified by route, seed {M.SEED}",
        "- Target: `days_to_sale` (days). Baseline = training median.",
        "- `gross_margin_pct` and `fx_gain_loss_kes` are post-sale quantities (leakage in a real pre-sale setting); kept per brief.",
        "- Late sales are right-censored at the as-of date, which biases targets for recent cohorts.", "",
        "## Test metrics", "", res.round(3).to_markdown(index=False), "",
        "## Top SHAP drivers (XGBoost, mean |SHAP| per original feature, test set)", "",
        top.round(3).rename("mean_abs_shap").to_frame().to_markdown(), "",
        "Plots: `days_to_sale_shap_summary.png`, `days_to_sale_feature_importance.png` (also in MLflow).",
        "SHAP shows what the model uses on simulated data, not a causal effect.", "",
    ]
    (M.ARTIFACTS / "days_to_sale_summary.md").write_text("\n".join(md), encoding="utf-8")
    print(res.round(3).to_string(index=False))
    print("Top SHAP drivers:\n" + top.head(3).round(3).to_string())
    print(M.CAVEAT)


if __name__ == "__main__":
    main()
