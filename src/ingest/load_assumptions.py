"""Load assumption CSVs into raw.assumed_* (is_assumed = true)."""
from __future__ import annotations

import pandas as pd

from common import RAW, connect, rel, snake, write_table


def main(con=None) -> dict[str, int]:
    own = con is None
    con = con or connect()
    counts = {}
    files = sorted((RAW / "assumptions").glob("*.csv"))
    if not files:
        print("  [assumptions] no CSVs found; skipping")
    for p in files:
        df = pd.read_csv(p, encoding="utf-8-sig")
        df.columns = [snake(c) for c in df.columns]
        df["is_assumed"] = True
        df["source_file"] = rel(p)
        counts[f"assumed_{snake(p.stem)}"] = write_table(con, f"assumed_{snake(p.stem)}", df)
    if own:
        con.close()
    return counts


if __name__ == "__main__":
    print(main())
