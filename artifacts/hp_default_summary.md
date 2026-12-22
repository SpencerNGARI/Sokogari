# Financed-sale default-risk model summary

**SYNTHETIC DATA CAVEAT:** all yard sales, days-to-sale and payment/default outcomes come from the Sokogari simulator (`is_simulated = true`). These models demonstrate methodology only: no real-world predictive lift or causal effect is claimed, and results mostly reflect the simulator's own assumptions.

- Financed sales: 315 (hire_purchase, bank_sacco_finance, layby); defaults (`is_default_90plus`): 25 (7.9%). Stratified 70/30 split, seed 2026; test set has 8 positives.
- Class balancing: `class_weight='balanced'` (logistic) and `scale_pos_weight` (XGBoost).
- With so few positives, test metrics are very noisy; read the 5-fold CV ROC-AUC (mean, sd) and the prevalence baseline for PR-AUC alongside them.
- The simulator draws defaults from a hidden risk class that is not a feature, so weak signal is expected.
- Excluded as leakage: total_due/collected, arrears, max_dpd, instalment counts.

## Test metrics

| model             |   roc_auc |   pr_auc |   precision |   recall |   cv5_roc_auc_mean |   cv5_roc_auc_sd |   baseline_pr_auc_prevalence |
|:------------------|----------:|---------:|------------:|---------:|-------------------:|-----------------:|-----------------------------:|
| logistic_balanced |     0.602 |    0.116 |       0.121 |      0.5 |              0.586 |            0.118 |                        0.084 |
| xgboost_balanced  |     0.621 |    0.118 |       0     |      0   |              0.557 |            0.13  |                        0.084 |

## Confusion matrices (test)

- `logistic_balanced` (rows = actual no/yes, cols = predicted no/yes @0.5): [[58, 29], [4, 4]]
- `xgboost_balanced` (rows = actual no/yes, cols = predicted no/yes @0.5): [[77, 10], [8, 0]]

## Top SHAP drivers (XGBoost, mean |SHAP| per original feature, test set)

|                  |   mean_abs_shap |
|:-----------------|----------------:|
| payment_mode     |           1.125 |
| gross_margin_pct |           0.792 |
| days_to_sale     |           0.545 |
| crsp_kes         |           0.542 |
| fx_gain_loss_kes |           0.4   |

Plots: `hp_default_shap_summary.png`, `hp_default_confusion_*.png` (also in MLflow).
SHAP shows what the model uses on simulated data, not a causal effect.
