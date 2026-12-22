# Days-to-sale model summary

**SYNTHETIC DATA CAVEAT:** all yard sales, days-to-sale and payment/default outcomes come from the Sokogari simulator (`is_simulated = true`). These models demonstrate methodology only: no real-world predictive lift or causal effect is claimed, and results mostly reflect the simulator's own assumptions.

- Sold units: 562 (train 421 / test 141), random split stratified by route, seed 2026
- Target: `days_to_sale` (days). Baseline = training median.
- `gross_margin_pct` and `fx_gain_loss_kes` are post-sale quantities (leakage in a real pre-sale setting); kept per brief.
- Late sales are right-censored at the as-of date, which biases targets for recent cohorts.

## Test metrics

| model           |    mae |   rmse |     r2 |
|:----------------|-------:|-------:|-------:|
| median_baseline | 28.156 | 43.892 | -0.054 |
| ridge           | 32.146 | 43.49  | -0.035 |
| xgboost         | 34.824 | 47.767 | -0.249 |

## Top SHAP drivers (XGBoost, mean |SHAP| per original feature, test set)

|                  |   mean_abs_shap |
|:-----------------|----------------:|
| gross_margin_pct |           5.274 |
| mfg_year         |           4.741 |
| landed_cost_kes  |           4.615 |
| crsp_kes         |           4.546 |
| body_type        |           4.436 |

Plots: `days_to_sale_shap_summary.png`, `days_to_sale_feature_importance.png` (also in MLflow).
SHAP shows what the model uses on simulated data, not a causal effect.
