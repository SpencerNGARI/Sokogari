"""Load KNBS registration tables into raw.*"""
from __future__ import annotations

import pandas as pd

from common import RAW, connect, rel, write_table

FILES = {
    "knbs_annual_registrations": RAW / "knbs" / "kenya_vehicle_registrations_2021_2025.csv",
    "knbs_monthly_registrations": RAW / "knbs" / "kenya_vehicle_registrations_jul2025_jun2026.csv",
}


def load(path) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
    first = df.columns[0]
    out = df.rename(columns={first: "vehicle_type"})
    long = out.melt(id_vars="vehicle_type", var_name="period_label", value_name="registrations_raw")
    long["is_provisional"] = long["period_label"].str.contains(r"\*")
    long["period_label"] = long["period_label"].str.replace("*", "", regex=False).str.strip()
    long["registrations"] = pd.to_numeric(long["registrations_raw"].str.replace(",", ""), errors="coerce")
    long["source_file"] = rel(path)
    return long


def main(con=None) -> dict[str, int]:
    own = con is None
    con = con or connect()
    counts = {}
    for table, path in FILES.items():
        df = load(path)
        null = int(df.registrations.isna().sum())
        if null:
            print(f"  [knbs] {table}: {null} non-numeric values")
        counts[table] = write_table(con, table, df)
    if own:
        con.close()
    return counts


if __name__ == "__main__":
    print(main())
