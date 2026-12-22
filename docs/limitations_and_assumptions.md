# Limitations and assumptions

Everything below is either **simulated**, **assumed**, or **unverified**. Treat all outputs as illustrative until re-validated on real KRA schedules and real yard ledgers.

| # | Area | Assumption / limitation | Where it lives | Status |
|---|---|---|---|---|
| 1 | KRA CRSP (July 2025) | File used as reference input only. Its legal/effective status and reuse terms are **not confirmed**; the brief marks it subject to legal/iCMS verification. | `data/raw/kra/`, `docs/data_sources.md` | Unverified |
| 2 | Import duty and excise | 25% import duty and the excise bands come from the "kra_published_guide" seed with `verified_flag = false`; they are effective-dated but not reconciled with the Gazette/iCMS. Third-party sources may quote different rates. | `seed_kra_tax_rates.csv` | Unverified |
| 3 | RDL, IDF, VAT | Statutory rates entered as reference values; not checked against current schedules. | `seed_kra_tax_rates.csv` | Unverified |
| 4 | 2 Mazda MX-30 rows | No CRSP value in the KRA sheet. Rows are kept; `not_null(crsp_kes)` runs with `severity: warn`, so every `dbt test` shows 1 warning. | `stg_kra_crsp_vehicles` | Known data gap |
| 5 | 1,428 `excise_assumed_zero` rows | Of 63,324 `fct_landed_cost_reference` rows, 1,428 (HP-rated trucks, CNG, blank fuel, etc.) have no usable engine size, so excise is set to 0. Petrol vehicles ≤ 1000 cc also get 0% excise (no band in the seed). | `int_vehicle_tax_profile` | Assumed |
| 6 | Dealer margin / depreciation | 25% dealer margin stripped from CRSP (`crsp_dealer_margin_pct`); direct-import depreciation bands from the 2025 template. Local-route "value" is depreciated CRSP, a valuation proxy, not a market price. | `dbt_project.yml`, seeds | Assumed |
| 7 | Clearing / port / inspection fees | KEBS/PVoC, clearing agent, port/CFS, auction, inland transport, NTSA and insurance are round placeholders. | `seed_clearing_fees.csv` (`is_assumed = true`) | Placeholder |
| 8 | RECTS, transit bond, border and haulage costs | RECTS fee USD 40, bond USD 150 (SS/DRC), border fees and haulage per day are generator constants/seed values. | `generate_transit_deals.py`, `seed_destination_assumptions.csv` | Placeholder |
| 9 | Re-export drawback | 70% of Kenyan duties assumed recoverable on cleared re-export. The rule itself is unverified. Results for `cleared_reexport_assumed` depend directly on this. | `generate_transit_deals.py` (`REEXPORT_DRAWBACK_PCT`) | Unverified rule |
| 10 | Destination duties | UG/RW/BI/TZ/SS/DRC rates are placeholder blended percentages of customs value, **borne by the buyer** and shown only as `assumed_dest_duty_kes`; they are not in the yard's margin. | `seed_destination_assumptions.csv` | Assumed, unverified |
| 11 | Transit regimes | SCT/RECTS applied to UG, RW, BI and transit bond + RECTS to SS, DRC as given in the brief; mechanics and fees not verified. | seed, generator | Assumed |
| 12 | Tanzania | Modelled as cleared re-export only (no transit flow, no RECTS). | generator | Assumed |
| 13 | Regional FX quotes | CBK UGX/TZS/RWF/BIF quote units are unconfirmed, so they are stored as indicative only; SSP has no CBK rate; DRC priced in USD; KES = 1. JPY is quoted per 100 and divided by 100 (`needs_manual_confirmation = true`). | `stg_cbk_fx_rates`, `sim_transit_deals` | Indicative |
| 14 | Simulated yard ledger | All acquisitions, sales, payments, arrears and days-to-sale are synthetic. Route mix, payment mix, hire-purchase terms (1.5%/month flat markup), risk bands, margins and lead times are configuration choices. | `src/sim/config.py` | Simulated |
| 15 | Simulated transit deals | 120 deals; flow mix (75% transit outside TZ), markup and costs are configuration choices. | `generate_transit_deals.py` | Simulated |
| 16 | ML baselines | Models are trained on simulated outcomes and show no real-world lift (see [model_card.md](model_card.md)). | `src/models` | Demo only |
| 17 | KNBS data | 2025 (annual) and 2026 (monthly) values are provisional; only used for seasonality weights. | `data/raw/knbs/` | Provisional |
| 18 | Tooling verification | Metabase/Postgres/Docker and Power BI artefacts are specs and scripts that were **not run** end to end here (Docker was not running; Power BI not opened). Python, dbt and the DuckDB pipeline were run locally. | `bi/`, `docker-compose.yml` | Untested |
| 19 | CI | `.github/workflows/ci.yml` has not run on GitHub; its commands were checked locally. It does not run ingest, `dbt run/test` or model training (needs raw data). | `.github/workflows/ci.yml` | Not executed |

Reference rules to verify before any tax figure is treated as final: KRA Gazette notices, the iCMS schedule, EAC CET/SCT rules, and each destination country's revenue authority.
