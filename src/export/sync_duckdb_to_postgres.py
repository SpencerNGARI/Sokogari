"""Idempotently copy dbt tables from DuckDB into PostgreSQL (sokogari_bi) for Metabase.

DuckDB + dbt stay the single source of truth; this script only copies finished tables.
Each table is dropped and re-created in one transaction, then row counts are asserted equal.

Usage:  .venv/Scripts/python src/export/sync_duckdb_to_postgres.py [--dry-run]
Config: POSTGRES_USER, POSTGRES_PASSWORD, BI_SERVING_DB (+ optional POSTGRES_HOST/PORT)
        from the environment or a repo-root .env file.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import duckdb
import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
DUCKDB_PATH = ROOT / "data" / "warehouse" / "sokogari.duckdb"

TABLES = [
    ("marts", "fct_landed_cost_reference"),
    ("marts", "fct_yard_unit_economics"),
    ("marts", "fct_customer_receivables"),
    ("marts", "fct_receivables_by_payment_mode"),
    ("marts", "mart_route_payment_summary"),
    ("staging", "stg_kra_crsp_vehicles"),
    ("staging", "stg_cbk_fx_rates"),
]

SIMPLE_TYPES = {
    "VARCHAR": "text", "BOOLEAN": "boolean", "DATE": "date", "TIMESTAMP": "timestamp",
    "TIMESTAMP WITH TIME ZONE": "timestamptz", "TIME": "time",
    "TINYINT": "smallint", "SMALLINT": "smallint", "INTEGER": "integer", "BIGINT": "bigint",
    "UTINYINT": "smallint", "USMALLINT": "integer", "UINTEGER": "bigint", "UBIGINT": "numeric",
    "HUGEINT": "numeric", "FLOAT": "real", "DOUBLE": "double precision",
}


def pg_type(duck_type: str) -> str:
    t = duck_type.upper()
    if t in SIMPLE_TYPES:
        return SIMPLE_TYPES[t]
    if re.fullmatch(r"DECIMAL\(\d+,\d+\)", t):
        return t.lower().replace("decimal", "numeric")
    raise ValueError(f"Unmapped DuckDB type: {duck_type}")


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k in env or k.startswith(("POSTGRES_", "BI_"))})
    return env


def create_ddl(schema: str, table: str, cols: list[tuple[str, str]]) -> sql.Composed:
    body = sql.SQL(", ").join(sql.SQL("{} {}").format(sql.Identifier(n), sql.SQL(pg_type(t))) for n, t in cols)
    return sql.SQL("CREATE TABLE {}.{} ({})").format(sql.Identifier(schema), sql.Identifier(table), body)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="Only read DuckDB: show columns/row counts, skip Postgres")
    args = ap.parse_args()

    duck = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    meta = {}
    for schema, table in TABLES:
        cols = duck.execute(
            "select column_name, data_type from information_schema.columns "
            "where table_schema=? and table_name=? order by ordinal_position", [schema, table]).fetchall()
        if not cols:
            sys.exit(f"ERROR: {schema}.{table} not found in DuckDB. Run dbt first.")
        n = duck.execute(f'select count(*) from "{schema}"."{table}"').fetchone()[0]
        meta[(schema, table)] = (cols, n)

    if args.dry_run:
        for (s, t), (cols, n) in meta.items():
            print(f"{s}.{t:<34} duckdb_rows={n:<7} cols={len(cols)}  (types ok: {all(pg_type(c[1]) for c in cols)})")
        return 0

    env = load_env()
    for k in ("POSTGRES_USER", "POSTGRES_PASSWORD", "BI_SERVING_DB"):
        if not env.get(k):
            sys.exit(f"ERROR: {k} not set (copy .env.example to .env)")
    conn = psycopg.connect(host=env.get("POSTGRES_HOST", "localhost"), port=int(env.get("POSTGRES_PORT", 5432)),
                           user=env["POSTGRES_USER"], password=env["POSTGRES_PASSWORD"],
                           dbname=env["BI_SERVING_DB"])
    failures = []
    print(f"{'table':<42}{'duckdb':>9}{'postgres':>10}  match")
    for (schema, table), (cols, n_duck) in meta.items():
        with conn.transaction():  # all-or-nothing per table
            with conn.cursor() as cur:
                cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
                cur.execute(sql.SQL("DROP TABLE IF EXISTS {}.{}").format(sql.Identifier(schema), sql.Identifier(table)))
                cur.execute(create_ddl(schema, table, cols))
                src = duck.execute(f'select * from "{schema}"."{table}"')
                with cur.copy(sql.SQL("COPY {}.{} FROM STDIN").format(sql.Identifier(schema), sql.Identifier(table))) as cp:
                    while rows := src.fetchmany(5000):
                        for r in rows:
                            cp.write_row(r)
                cur.execute(sql.SQL("SELECT count(*) FROM {}.{}").format(sql.Identifier(schema), sql.Identifier(table)))
                n_pg = cur.fetchone()[0]
        ok = n_pg == n_duck
        print(f"{schema + '.' + table:<42}{n_duck:>9}{n_pg:>10}  {'OK' if ok else 'MISMATCH'}")
        if not ok:
            failures.append(f"{schema}.{table}: duckdb={n_duck} postgres={n_pg}")
    conn.close()
    assert not failures, "Row count mismatch: " + "; ".join(failures)
    print("All row counts match.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
