"""Lightweight structure checks that run without data/raw or the DuckDB warehouse."""
import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DIRS = ["data/raw", "data/simulated", "data/warehouse", "src/ingest", "src/sim", "src/models",
                 "dbt_project/models/staging", "dbt_project/models/marts", "dbt_project/seeds", "docs",
                 "bi/metabase", "bi/powerbi"]

SEED_COLUMNS = {
    "seed_kra_tax_rates": {"tax_code", "rate", "base_rule", "effective_from", "effective_to", "source_type", "verified_flag"},
    "seed_crsp_depreciation_direct": {"age_from_months", "age_to_months", "depreciation_pct", "effective_from"},
    "seed_clearing_fees": {"fee_code", "fee_kes", "fee_stage", "is_assumed", "verified_flag"},
    "seed_destination_assumptions": {"country_code", "country_name", "corridor_regime", "rects_required",
                                     "assumed_dest_duty_pct", "currency_code", "transit_days_min", "transit_days_max",
                                     "border_fee_usd_assumed", "is_assumed", "verified_flag"},
}

RAW_TABLES = {"kra_crsp_vehicles", "kra_crsp_motorcycles", "kra_crsp_other_raw", "kra_depreciation_schedules",
              "cbk_fx_rates", "knbs_annual_registrations", "knbs_monthly_registrations"}


@pytest.mark.parametrize("d", REQUIRED_DIRS)
def test_required_dirs(d):
    assert (ROOT / d).is_dir(), d


@pytest.mark.parametrize("seed,cols", SEED_COLUMNS.items())
def test_seed_columns(seed, cols):
    with open(ROOT / "dbt_project" / "seeds" / f"{seed}.csv", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    assert cols <= set(reader.fieldnames)
    assert rows


def test_assumption_seeds_never_marked_verified():
    for seed in ("seed_destination_assumptions", "seed_clearing_fees", "seed_kra_tax_rates"):
        with open(ROOT / "dbt_project" / "seeds" / f"{seed}.csv", newline="", encoding="utf-8") as f:
            assert all(r["verified_flag"].lower() == "false" for r in csv.DictReader(f)), seed


def test_auris_unit_test_present():
    assert (ROOT / "dbt_project" / "tests" / "test_kra_auris_worked_example.sql").is_file()


def test_sources_declare_raw_tables():
    text = (ROOT / "dbt_project" / "models" / "staging" / "sources.yml").read_text(encoding="utf-8")
    assert all(f"name: {t}" in text for t in RAW_TABLES)


def test_every_model_has_sql():
    models = list((ROOT / "dbt_project" / "models").rglob("*.sql"))
    assert len(models) >= 19
    assert all(m.read_text(encoding="utf-8").strip() for m in models)


def test_env_is_git_ignored():
    assert ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
