"""Load data/simulated/sim_*.csv into raw_sim (idempotent replace)."""
from __future__ import annotations

from common import ROOT, connect

SIM = ROOT / "data" / "simulated"
EXPECTED = ["sim_acquisitions", "sim_sales", "sim_payments", "sim_transit_deals"]


def main(con=None) -> dict[str, int]:
    own = con is None
    con = con or connect()
    con.execute("CREATE SCHEMA IF NOT EXISTS raw_sim")
    counts = {}
    missing = [t for t in EXPECTED if not (SIM / f"{t}.csv").exists()]
    if missing:
        print(f"  [raw_sim] WARNING missing simulated files (run the generators): {missing}")
    for p in sorted(SIM.glob("sim_*.csv")):
        t = p.stem
        con.execute(f"CREATE OR REPLACE TABLE raw_sim.{t} AS SELECT * FROM read_csv_auto('{p.as_posix()}', header=true)")
        row = con.execute(f"select count(*) from raw_sim.{t}").fetchone()
        counts[t] = row[0] if row is not None else 0
    if own:
        con.close()
    return counts


if __name__ == "__main__":
    for t, n in main().items():
        print(f"raw_sim.{t}: {n}")
