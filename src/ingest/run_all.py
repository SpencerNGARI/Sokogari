"""Run all raw loaders idempotently and print row counts for raw.*"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import load_assumptions, load_cbk, load_knbs, load_kra  # noqa: E402
from common import DB_PATH, connect  # noqa: E402


def main() -> None:
    con = connect()
    for mod in (load_kra, load_cbk, load_knbs, load_assumptions):
        print(f"Running {mod.__name__} ...")
        mod.main(con)
    tables = [r[0] for r in con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema='raw' ORDER BY 1").fetchall()]
    print(f"\n{DB_PATH}\n{'table':<40}{'rows':>10}")
    for t in tables:
        row = con.execute(f'SELECT count(*) FROM raw.{t}').fetchone()
        count = row[0] if row is not None else 0
        print(f"raw.{t:<36}{count:>10}")
    con.close()


if __name__ == "__main__":
    main()
