"""Load CBK daily KES exchange rates into raw.cbk_fx_rates."""
from __future__ import annotations

import re

import pandas as pd

from common import RAW, connect, rel, write_table

SRC = RAW / "cbk" / "daily-kes-exchange-rates-2026-12-22.csv"


def main(con=None) -> dict[str, int]:
    own = con is None
    con = con or connect()
    df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    df = df.rename(columns={"currency": "currency_name", "exchange_rate": "quoted_rate_kes"})
    df["rate_date"] = pd.to_datetime(df["date"], format="%d/%m/%Y", errors="coerce").dt.date
    bad = int(df["rate_date"].isna().sum())
    if bad:
        print(f"  [cbk] WARNING {bad} rows with unparseable dates")
    df = df.drop(columns="date")
    df["quoted_rate_kes"] = pd.to_numeric(df["quoted_rate_kes"], errors="coerce")

    def code(n: str) -> str | None:
        if not isinstance(n, str):
            return None
        n = n.upper()
        return "USD" if n.startswith("US DOLLAR") else "JPY" if n.startswith("JAPANESE YEN") else None

    def quote_units(n: str) -> int:
        if not isinstance(n, str):
            return 1
        m = re.search(r"\((\d+)\)", n)
        return int(m.group(1)) if m else 1

    df["currency_code"] = df["currency_name"].map(code)
    df["quote_units"] = df["currency_name"].map(quote_units)
    df["kes_per_unit"] = df["quoted_rate_kes"] / df["quote_units"]
    # USD/JPY retained for modelling; other currencies kept as metadata rows
    df["is_target_currency"] = df["currency_code"].notna()
    df["needs_manual_confirmation"] = df["quote_units"] != 1
    df["source_file"] = rel(SRC)
    n_conf = df.loc[df.needs_manual_confirmation, "currency_name"].unique().tolist()
    print(f"  [cbk] quote convention taken from label; confirm manually: {n_conf} (per 100 units, /100 applied)")
    print(f"  [cbk] dates {df.rate_date.min()} .. {df.rate_date.max()}")
    out = {"cbk_fx_rates": write_table(con, "cbk_fx_rates", df)}
    if own:
        con.close()
    return out


if __name__ == "__main__":
    print(main())
