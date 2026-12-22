"""Load KRA CRSP workbook and valuation template into raw.*"""
from __future__ import annotations

import openpyxl
import pandas as pd
import xlrd

from common import RAW, connect, rel, snake, unique_cols, write_table

CRSP = RAW / "kra" / "New-CRSP---July-2025.xlsx"
TEMPLATE = RAW / "kra" / "NEW-Motor-Vehicle-Valuation-Template--Effective--1st-July-2023-final.xls"


def find_header(rows: list[tuple], must: tuple[str, ...] = ("make", "model")) -> int | None:
    for i, r in enumerate(rows[:15]):
        cells = {snake(c) for c in r if c not in (None, "")}
        if all(m in cells for m in must):
            return i
    return None


def sheet_frame(rows: list[tuple], hdr: int, sheet: str, fname: str) -> pd.DataFrame:
    cols = unique_cols([snake(c) if c not in (None, "") else f"unnamed_{j}" for j, c in enumerate(rows[hdr])])
    data = [list(r) for r in rows[hdr + 1:] if any(c not in (None, "") for c in r)]
    df = pd.DataFrame(data, columns=cols)
    df = df.loc[:, [c for c in df.columns if not (c.startswith("unnamed_") and df[c].isna().all())]]
    df["source_sheet"] = sheet
    df["source_file"] = fname
    return df


def grid_frame(rows: list[list], sheet: str, fname: str) -> pd.DataFrame:
    """Wide raw grid: every cell kept as text, with sheet name and row index."""
    width = max((len(r) for r in rows), default=0)
    recs = []
    for i, r in enumerate(rows):
        rec = {"source_file": fname, "sheet_name": sheet, "row_index": i}
        for j in range(width):
            v = r[j] if j < len(r) else None
            rec[f"c{j:02d}"] = None if v in (None, "") else str(v)
        recs.append(rec)
    return pd.DataFrame(recs)


def main(con=None) -> dict[str, int]:
    own = con is None
    con = con or connect()
    veh, moto, depr, other = [], [], [], []
    notes = []
    wb = openpyxl.load_workbook(CRSP, read_only=True, data_only=True)
    fname = rel(CRSP)
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        title = ws.title
        low = title.lower()
        if "template" in low:
            depr.append(grid_frame([list(r) for r in rows], title, fname))
            notes.append(f"{title}: depreciation grid -> raw.kra_depreciation_schedules")
            continue
        hdr = find_header(rows)
        if "motor cycle" in low or "motorcycle" in low:
            hdr = hdr if hdr is not None else find_header(rows, ("make",))
            if hdr is not None:
                moto.append(sheet_frame(rows, hdr, title, fname))
            else:
                other.append(grid_frame([list(r) for r in rows], title, fname))
                notes.append(f"{title}: no Make header -> raw.kra_crsp_other_raw")
        elif hdr is not None:
            veh.append(sheet_frame(rows, hdr, title, fname))
        else:
            other.append(grid_frame([list(r) for r in rows], title, fname))
            notes.append(f"{title}: no Make/Model header -> raw.kra_crsp_other_raw (not standard vehicles)")

    book = xlrd.open_workbook(str(TEMPLATE))
    for sh in book.sheets():
        depr.append(grid_frame([list(sh.row_values(i)) for i in range(sh.nrows)], sh.name, rel(TEMPLATE)))

    counts = {}
    counts["kra_crsp_vehicles"] = write_table(con, "kra_crsp_vehicles", pd.concat(veh, ignore_index=True))
    if moto:
        counts["kra_crsp_motorcycles"] = write_table(con, "kra_crsp_motorcycles", pd.concat(moto, ignore_index=True))
    if other:
        counts["kra_crsp_other_raw"] = write_table(con, "kra_crsp_other_raw", pd.concat(other, ignore_index=True))
    counts["kra_depreciation_schedules"] = write_table(con, "kra_depreciation_schedules", pd.concat(depr, ignore_index=True))
    for n in notes:
        print("  [kra]", n)
    if own:
        con.close()
    return counts


if __name__ == "__main__":
    print(main())
