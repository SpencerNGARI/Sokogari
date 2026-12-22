# Model card — Phase 5 methodology demos

Scripts: [`src/models/train_days_to_sale.py`](../src/models/train_days_to_sale.py) and
[`src/models/train_hp_default_risk.py`](../src/models/train_hp_default_risk.py). Runs, parameters, metrics and SHAP plots are in
local MLflow (`artifacts/mlflow/`); summaries are in `artifacts/days_to_sale_summary.md` and `artifacts/hp_default_summary.md`.

> **These models are not predictive tools.** They are trained on simulated yard data and show **no real-world lift**.

## 1. Intended use
- **In scope:** demonstrating an ML workflow (feature selection, leakage control, baselines, class balancing, SHAP, experiment tracking) on top of dbt marts.
- **Out of scope:** pricing, stock-buying, credit approval, repossession or collections decisions, or any claim about what drives sales speed or default in a real yard.

## 2. Data and simulation limits
- Source tables: `marts.fct_yard_unit_economics` and `marts.fct_customer_receivables` (+ `staging.stg_kra_crsp_vehicles` for vehicle attributes).
- Vehicle profiles, CBK FX rates and monthly seasonality are real reference inputs. **Sales, days-to-sale, payments and defaults are generated** by `src/sim` (`is_simulated = true`).
- The simulator draws days-to-sale from a per-route lognormal and defaults from a hidden customer risk class that is **not available as a feature**. Weak signal is therefore expected and is not a modelling failure.
- Landed cost, and so margin, inherit the unverified tax rules and assumed fees listed in [limitations_and_assumptions.md](limitations_and_assumptions.md).
- Sample sizes: 562 sold units; 315 financed sales with 25 defaults (7.9%).

## 3. Leakage audit
| Model | Item | Treatment |
|---|---|---|
| Days-to-sale | `gross_margin_pct`, `fx_gain_loss_kes` | **Post-sale quantities.** Kept because the brief asked for them; they would be leakage in any real pre-sale prediction. Their appearance among top SHAP features is not evidence of usefulness. |
| Days-to-sale | Late sales are right-censored at the as-of date (2026-12-22) | Random split stratified by route used instead of a time split, which would be biased by censoring. Recent cohorts still look artificially fast. |
| Default risk | `total_due_kes`, `total_collected_kes`, `arrears_kes`, `max_dpd`, `instalments_late/missed` | **Excluded** — derived from the outcome. `total_due_kes` is also truncated at the as-of date. |
| Default risk | `payment_mode`, `days_to_sale`, `gross_margin_pct` | Known at or shortly after sale; kept. `payment_mode` is the top driver partly because simulated default probabilities differ by mode. |

## 4. Actual metrics (test set; seed 2026)

**Days-to-sale** — 141 test units. All models fail to beat the median baseline:

| Model | MAE (days) | RMSE | R² |
|---|---|---|---|
| Median baseline | 28.2 | 43.9 | −0.054 |
| Ridge | 32.1 | 43.5 | −0.035 |
| XGBoost | 34.8 | 47.8 | −0.249 |

Negative R² means the models do worse than predicting the mean. Top SHAP drivers (XGBoost): `gross_margin_pct`, `mfg_year`, `landed_cost_kes` — not interpretable beyond "what the model fitted to noise".

**Financed-sale default (90+ DPD)** — 95 test rows, **8 defaults**:

| Model | ROC-AUC | PR-AUC | Precision | Recall | 5-fold CV ROC-AUC |
|---|---|---|---|---|---|
| Logistic (balanced) | 0.602 | 0.116 | 0.121 | 0.50 | 0.586 ± 0.118 |
| XGBoost (balanced) | 0.621 | 0.118 | 0.000 | 0.00 | 0.557 ± 0.130 |

Prevalence (no-skill PR-AUC) is 0.084. With 8 positives, test metrics are extremely noisy and the CV estimates (0.56–0.59) show essentially weak, unstable ranking; XGBoost predicts no defaults at the 0.5 threshold. Top SHAP drivers: `payment_mode`, `gross_margin_pct`, `days_to_sale`.

## 5. Ethical and operational guardrails
- **Do not use these models, or numbers derived from them, for credit or pricing decisions.** Retrain on real yard history (DMS / iCMS / M-Pesa ledgers) first, with a time-based split and leakage review.
- Real default models touch customer credit: require consent and data-protection compliance (Kenya Data Protection Act), fairness review across customer groups, and a human override path.
- Re-check calibration and class balance on real data; do not reuse the balancing weights or thresholds from this demo.
- SHAP shows what a model used, not a cause. No causal claim is made anywhere in this project.
