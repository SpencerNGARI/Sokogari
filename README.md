# Sokogari

**East African Car Yard Trade Intelligence Platform** (`ea-car-yard-trade-intelligence`)

> **Honest status:** real reference data (KRA CRSP, CBK FX, KNBS registrations) anchors the vehicle and FX inputs; **all yard sales, repayments and cross-border deals are simulated**. Tax rules, fees and destination duties are unverified assumptions, and the ML models show no real-world lift. See [limitations_and_assumptions.md](docs/limitations_and_assumptions.md).

## Business question

Which sourcing route, vehicle type and customer payment mode produce the best margin and cash return after all import costs, holding time, FX movement and credit risk? Answer (on simulated data): [recommendation_memo.md](docs/recommendation_memo.md).

## Kenyan car-yard context

- **Mombasa gateway** — most used imports (largely from Japan) land at Mombasa port.
- **8-year age rule** — vehicles older than 8 years from year of manufacture cannot be imported for the Kenyan market.
- **RHD** — Kenya is a right-hand-drive market.
- **KEBS / PVoC** — pre-export verification of conformity and inspection are required.
- **SCT / RECTS transit** — vehicles transit from Mombasa to **UG, RW, BI, TZ, SS, DRC** under Single Customs Territory / Regional Electronic Cargo Tracking System controls.

## Architecture

```
Real anchors              Warehouse        Transform              Serve / analyse
KRA CRSP + template  ┐
CBK FX rates         ├─>  DuckDB (raw) ─> dbt: 7 seeds, 19 models ─> Metabase (Docker+Postgres)
KNBS registrations   ┘                     113 passing tests          Power BI (DAX + RLS)
Simulated yard + transit data (src/sim) ─> raw_sim ┘                  MLflow + SHAP (src/models)
                                                                         Streamlit app (src/app)
```

- 19 dbt models (staging, intermediate, marts), 7 seeds; `dbt test` = 113 pass + 1 expected warning (2 Mazda MX-30 rows with no CRSP value).
- The KRA 2017 Toyota Auris worked example is the unit test for the duty macro ([test](dbt_project/tests/test_kra_auris_worked_example.sql)).
- Metabase/Postgres/Docker and Power BI files are specs and scripts; they were **not run end to end** here. The Streamlit app was exercised headlessly (Streamlit `AppTest`) but not reviewed in a browser.

## Data: real vs simulated

| Layer | Location | Nature |
|---|---|---|
| **Real Reference Data** | `data/raw/` (`kra/`, `cbk/`, `knbs/`, `assumptions/`) | Published KRA, CBK and KNBS files; `assumptions/` holds labelled internal assumptions (`is_assumed=true`) |
| **Simulated Yard Data** | `data/simulated/` | Synthetic acquisitions, sales, payments, arrears, days-to-sale, transit deals (`is_simulated=true`) |

No Kaggle datasets are used. Real files in `data/raw/` are never modified by the pipeline. Provenance and licence status: [data_sources.md](docs/data_sources.md).

## Quickstart (reproduce locally)

Windows, from the repo root (use `.venv/bin/...` on Linux/macOS). Needs Python 3.11+ (CI uses 3.12).

```bash
python -m venv .venv
.venv/Scripts/python -c "import tomllib;print(*tomllib.load(open('pyproject.toml','rb'))['project']['dependencies'],sep='\n')" > requirements-full.txt
.venv/Scripts/python -m pip install -r requirements-full.txt

# 1. Load the real reference data into DuckDB (schema raw)
.venv/Scripts/python src/ingest/run_all.py

# 2. Seeds + the models the simulators read from
D="--project-dir dbt_project --profiles-dir dbt_project"
.venv/Scripts/dbt seed $D
.venv/Scripts/dbt run  $D --select +fct_landed_cost_reference stg_cbk_fx_rates stg_knbs_monthly_registrations

# 3. Simulate yard + transit data, load it into raw_sim
.venv/Scripts/python src/sim/generate_yard_transactions.py
.venv/Scripts/python src/sim/generate_transit_deals.py
.venv/Scripts/python src/ingest/load_simulated.py

# 4. Build and test everything
.venv/Scripts/dbt run  $D
.venv/Scripts/dbt test $D        # expect PASS=113 WARN=1 ERROR=0

# 5. ML methodology demos (MLflow in artifacts/mlflow)
.venv/Scripts/python src/models/train_days_to_sale.py
.venv/Scripts/python src/models/train_hp_default_risk.py
.venv/Scripts/mlflow ui --backend-store-uri sqlite:///artifacts/mlflow/mlflow.db
```

Scenario app (reads the DuckDB warehouse read-only; four tabs: overview, KRA duty simulator, FX sensitivity, transit and credit risk):

```bash
.venv/Scripts/streamlit run src/app/scenario_app.py
```

`requirements.txt` (repo root) lists only the five packages the app needs, so Streamlit Community Cloud installs quickly; `requirements-streamlit.txt` is an identical copy. The full dependency list stays in `pyproject.toml`. The warehouse file is git-ignored, so a hosted deployment also needs `data/warehouse/sokogari.duckdb` supplied.

BI layer (needs Docker running): see [bi/metabase/README.md](bi/metabase/README.md). Repo checks as run in CI:
`.venv/Scripts/python -m compileall src/`, `.venv/Scripts/python -m pytest tests`, `.venv/Scripts/dbt parse $D`.
Simulated outputs are seeded and reproducible (`default_rng(2026)` / `202606`).

## Documentation

- [Data sources and licence status](docs/data_sources.md)
- [Model card](docs/model_card.md) — Phase 5 ML demos, leakage audit, actual metrics
- [Limitations and assumptions](docs/limitations_and_assumptions.md) — every assumed or unverified rule
- [Recommendation memo](docs/recommendation_memo.md) — one-page MD summary (simulated figures)
- [Metabase dashboard spec](bi/metabase/dashboard_spec.md) · [Power BI model design](bi/powerbi/model_design.md) (also [DAX measures](bi/powerbi/measures.dax), [RLS roles](bi/powerbi/rls_roles.md))

## Phase 2 unit test: `fct_landed_cost`

The KRA 2017 Toyota Auris worked example is the unit test for the landed-cost duty macro (`calc_kra_duties`):

- CRSP: KSh 2,355,704
- Margin: 25%
- Depreciation: 40%
- CIF: KSh 623,855.40
- Duties: KSh 541,194.56

Computed: CIF 623,855.4041 and duties 541,194.5631, within 0.05 KSh.

## Why two BI tools

- **Portability & reproducibility** — Metabase (open source) runs via Docker on PostgreSQL, so anyone can reproduce the dashboards.
- **DAX, modelling & row-level security** — Power BI demonstrates semantic modelling, DAX and RLS.
- **Single source of truth in dbt** — both tools read the same dbt-modelled marts, so metrics are defined once.

## ⚠️ Tax figures disclaimer

Verify all KRA/CRSP rates against the official Gazette and iCMS schedules before treating any tax figure as final.

## Layout

```
data/raw/        real reference data (read-only)
data/simulated/  synthetic yard and transit data (git-ignored CSVs)
data/warehouse/  DuckDB file (git-ignored)
src/ingest/      ingestion code          src/sim/     simulators
src/export/      DuckDB -> Postgres sync  src/models/  ML demos
src/app/         Streamlit scenario app
dbt_project/     seeds, staging, intermediate, marts, tests
bi/              Metabase and Power BI specs
docs/            documentation   artifacts/   ML summaries, plots, MLflow store
```
