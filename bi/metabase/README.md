# Sokogari BI layer — PostgreSQL + Metabase

DuckDB (`data/warehouse/sokogari.duckdb`) and dbt remain the single source of truth. This stack only **serves** the
finished dbt tables to Metabase: DuckDB -> `sync_duckdb_to_postgres.py` -> Postgres `sokogari_bi` -> Metabase.
Metabase questions must not re-implement tax or margin logic (see [dashboard_spec.md](dashboard_spec.md)).

All yard data is simulated; reference tax figures are indicative and unverified.

## Prerequisites
- Docker Desktop running (`docker version` shows a Server section)
- Repo `.venv` set up (`python -m venv .venv` then `.venv/Scripts/pip install -e .`)
- dbt models built (run from the repo root):
  ```
  .venv/Scripts/dbt seed --project-dir dbt_project --profiles-dir dbt_project
  .venv/Scripts/dbt run  --project-dir dbt_project --profiles-dir dbt_project
  ```

## 1. Configure credentials
```
cp .env.example .env        # PowerShell: Copy-Item .env.example .env
```
Edit `.env` and set a real `POSTGRES_PASSWORD`. `.env` is git-ignored; never commit it.

## 2. Start Postgres and Metabase
```
docker compose up -d
docker compose ps           # postgres should be "healthy"; Metabase takes ~1-2 min on first start
docker compose logs -f metabase
```
On first start with an empty volume, `docker/postgres/init/01_create_serving_db.sh` creates the `sokogari_bi` database
(Postgres' own `POSTGRES_DB`, default `metabase_app`, is Metabase's application database).
If the volume already existed, create it by hand:
```
docker compose exec postgres psql -U sokogari -d metabase_app -c "CREATE DATABASE sokogari_bi"
```

## 3. Sync dbt tables into Postgres
```
.venv/Scripts/python src/export/sync_duckdb_to_postgres.py
```
Idempotent: each table is dropped and re-created in a transaction, then DuckDB and Postgres row counts are compared
and the script fails on any mismatch. Tables copied: `marts.fct_landed_cost_reference`, `marts.fct_yard_unit_economics`,
`marts.fct_customer_receivables`, `marts.fct_receivables_by_payment_mode`, `marts.mart_route_payment_summary`,
`staging.stg_kra_crsp_vehicles`, `staging.stg_cbk_fx_rates`.
Preview without Postgres: add `--dry-run`. Re-run this after every `dbt run`.

Close any DuckDB writer (e.g. a running dbt command) first; the script opens the file read-only.

## 4. Connect Metabase to `sokogari_bi`
1. Open http://localhost:3000 and complete the first-run setup (admin account).
2. **Add your data** (or Admin -> Databases -> Add database) -> **PostgreSQL**:
   | Field | Value |
   |---|---|
   | Display name | Sokogari BI |
   | Host | `postgres` (the compose service name; use `localhost` only if Metabase runs outside Docker) |
   | Port | `5432` |
   | Database name | `sokogari_bi` (= `BI_SERVING_DB`) |
   | Username / Password | `POSTGRES_USER` / `POSTGRES_PASSWORD` from `.env` |
3. Save, then Admin -> Databases -> Sokogari BI -> **Sync database schema now**.
4. Build the five dashboards from [dashboard_spec.md](dashboard_spec.md): New -> SQL query, paste each query, set the
   variable types (date -> Date, others -> Text/Field filter), choose the chart type, and add to the dashboard.

## Operations
| Task | Command |
|---|---|
| Stop | `docker compose down` |
| Stop and delete all data (Metabase config + served tables) | `docker compose down -v` |
| Refresh data | dbt run -> sync script (step 3) |
| Check Postgres | `docker compose exec postgres psql -U sokogari -d sokogari_bi -c "\dt marts.*"` |

Notes: `metabase/metabase:latest` is unpinned — pin a version tag in `docker-compose.yml` for strict reproducibility.
Postgres is published on host port 5432; change the left side of the mapping if that port is taken.
