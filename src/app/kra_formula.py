"""KRA CRSP valuation formula (pure Python mirror of the dbt macro `calc_kra_duties`).

    CIF = CRSP / (1+margin) / (1+VAT) / (1+excise) / (1+import duty) * (1 - depreciation)
    import duty = CIF * duty rate;  excise = (CIF + duty) * rate;  VAT = (CIF + duty + excise) * rate
    RDL, IDF    = CIF * rate

Tax rates are UNVERIFIED assumptions; verify against the Gazette / iCMS before use.
"""
from __future__ import annotations

AURIS = dict(crsp_kes=2_355_704.00, dealer_margin_pct=0.25, depreciation_pct=0.40, import_duty_rate=0.25,
             excise_rate=0.25, vat_rate=0.16, rdl_rate=0.02, idf_rate=0.035)
AURIS_CIF, AURIS_DUTIES = 623_855.40, 541_194.56
TOLERANCE = 0.05


def calc_duties(crsp_kes: float, dealer_margin_pct: float, depreciation_pct: float, import_duty_rate: float,
                excise_rate: float, vat_rate: float, rdl_rate: float, idf_rate: float) -> dict[str, float]:
    cif = (crsp_kes / (1 + dealer_margin_pct) / (1 + vat_rate) / (1 + excise_rate) / (1 + import_duty_rate)
           * (1 - depreciation_pct))
    duty = cif * import_duty_rate
    excise = (cif + duty) * excise_rate
    vat = (cif + duty + excise) * vat_rate
    rdl, idf = cif * rdl_rate, cif * idf_rate
    total = duty + excise + vat + rdl + idf
    return {"CIF (customs value)": cif, "Import duty": duty, "Excise": excise, "VAT": vat, "RDL": rdl, "IDF": idf,
            "Total duties": total, "CIF + duties": cif + total}


def auris_check() -> tuple[bool, float, float]:
    """Returns (ok, cif_delta, duties_delta) for the KRA 2017 Toyota Auris worked example."""
    r = calc_duties(**AURIS)
    d_cif = r["CIF (customs value)"] - AURIS_CIF
    d_tot = r["Total duties"] - AURIS_DUTIES
    return abs(d_cif) <= TOLERANCE and abs(d_tot) <= TOLERANCE, d_cif, d_tot
