"""Generate 120 SIMULATED cross-border deals (Kenya gateway -> UG, RW, BI, TZ, SS, DRC).

Two flows are modelled separately:
  transit_sct_rects        goods move under EAC SCT / RECTS (UG, RW, BI) or transit bond + RECTS (SS, DRC);
                           no Kenyan import taxes are paid.
  cleared_reexport_assumed Kenyan duties are paid on clearance, then the vehicle is sold abroad.
                           The re-export tax treatment (duty drawback) is an ASSUMPTION: is_assumed = true,
                           rule_verified = false. Nothing here is a KRA-verified rule.

Destination duties live in the dbt seed seed_destination_assumptions (assumed, unverified) and are applied in dbt;
they are not used to price anything here except via the market price markup.
Run order: dbt seed -> this script -> load_simulated.py -> dbt run/test.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "warehouse" / "sokogari.duckdb"
OUT = ROOT / "data" / "simulated" / "sim_transit_deals.csv"

SEED = 202606
N_DEALS = 120
START, END_ORDER = date(2024, 6, 1), date(2026, 7, 31)   # all deals finish before the as-of date
AS_OF = date(2026, 12, 22)

DEST_MIX = {"UG": 0.30, "RW": 0.12, "BI": 0.08, "TZ": 0.15, "SS": 0.15, "DRC": 0.20}
TRANSIT_SHARE_ELSEWHERE = 0.75           # P(transit flow) where both flows are possible; TZ is cleared re-export only
IMPORT_LEAD_DAYS = (35, 75)               # order -> arrival at Mombasa
DWELL_DAYS = {"transit_sct_rects": (1, 3), "cleared_reexport_assumed": (4, 10)}   # Mombasa arrival -> release
SALE_LAG_DAYS = (0, 14)
INVOICE_SHARE = (0.85, 0.97)
MARKUP_MEAN, MARKUP_SD, MARKUP_MIN, MARKUP_MAX = 0.28, 0.07, 0.08, 0.50   # destination price over customs value
AGES = {3: 0.25, 5: 0.45, 7: 0.30}
USD_INVOICE_SHARE = 0.70
# ASSUMED parameters (placeholders, unverified)
RECTS_FEE_USD = 40.0
TRANSIT_BOND_USD = 150.0                  # SS / DRC only
HAULAGE_USD_PER_DAY, HAULAGE_USD_BASE = 40.0, (200.0, 500.0)
REEXPORT_DRAWBACK_PCT = 0.70              # share of Kenyan duties assumed recoverable on re-export (UNVERIFIED RULE)
DEST_FX_NAMES = {"UGX": "UGANDA SHILLING", "TZS": "TANZANIA SHILLING", "RWF": "RWANDA FRANC", "BIF": "BURUNDIAN FRANC"}


def asof_rate(s: pd.Series, d: date) -> float:
    return float(s.loc[:pd.Timestamp(d)].iloc[-1])


def main() -> None:
    rng = np.random.default_rng(SEED)
    con = duckdb.connect(str(DB), read_only=True)
    pool = con.execute("""
        select m.vehicle_id, m.age_years, m.base_value_kes as cif, m.total_duties_kes as duties, m.crsp_kes
        from marts.fct_landed_cost_reference m join staging.stg_kra_crsp_vehicles v using (vehicle_id)
        where m.route_code = 'direct_import' and v.crsp_kes is not null and v.engine_cc is not null
          and v.crsp_kes between 800000 and 8000000 and v.engine_cc <= 4500
        order by m.vehicle_id, m.age_years   -- fixed order => reproducible sampling""").df()
    fxdf = con.execute("select rate_date, currency_code, kes_per_unit from staging.stg_cbk_fx_rates order by rate_date").df()
    dest = con.execute("select * from seeds.seed_destination_assumptions").df().set_index("country_code")
    fees = con.execute("select fee_code, fee_kes from seeds.seed_clearing_fees").df().set_index("fee_code")["fee_kes"]
    con.close()
    fxdf["rate_date"] = pd.to_datetime(fxdf["rate_date"])
    fx = {c: g.set_index("rate_date")["kes_per_unit"].sort_index() for c, g in fxdf.groupby("currency_code")}
    port_clearing = float(fees["MOMBASA_PORT_CFS_HANDLING"] + fees["ICMS_CLEARING_AGENT"])
    pool = pool.assign(w=np.exp(-pool.crsp_kes / 2_500_000))
    idx = {a: g.reset_index(drop=True) for a, g in pool.groupby("age_years")}
    days = pd.date_range(START, END_ORDER).date

    rows = []
    for i in range(1, N_DEALS + 1):
        country = rng.choice(list(DEST_MIX), p=list(DEST_MIX.values()))
        d = dest.loc[country]
        flow = ("cleared_reexport_assumed" if country == "TZ"
                else "transit_sct_rects" if rng.random() < TRANSIT_SHARE_ELSEWHERE else "cleared_reexport_assumed")
        age = int(rng.choice(list(AGES), p=list(AGES.values())))
        g = idx[age]
        v = g.iloc[rng.choice(len(g), p=(g.w / g.w.sum()).values)]
        order = days[rng.integers(len(days))]
        arrive = order + timedelta(days=int(rng.integers(IMPORT_LEAD_DAYS[0], IMPORT_LEAD_DAYS[1] + 1)))
        dwell = int(rng.integers(DWELL_DAYS[flow][0], DWELL_DAYS[flow][1] + 1))
        release = arrive + timedelta(days=dwell)
        t_days = int(rng.integers(d.transit_days_min, d.transit_days_max + 1))
        sale = release + timedelta(days=t_days + int(rng.integers(SALE_LAG_DAYS[0], SALE_LAG_DAYS[1] + 1)))
        assert sale <= AS_OF

        ccy = "USD" if rng.random() < USD_INVOICE_SHARE else "JPY"
        fx_o, fx_c = asof_rate(fx[ccy], order), asof_rate(fx[ccy], arrive)
        inv_kes_order = v.cif * rng.uniform(*INVOICE_SHARE)
        invoice = round(inv_kes_order / fx_o, -1) if ccy == "USD" else round(inv_kes_order / fx_o, -3)
        purchase_cost = invoice * fx_c                      # KES paid when the vehicle lands at Mombasa
        usd_o, usd_s = asof_rate(fx["USD"], order), asof_rate(fx["USD"], sale)
        markup = float(np.clip(rng.normal(MARKUP_MEAN, MARKUP_SD), MARKUP_MIN, MARKUP_MAX))
        sale_usd = round(v.cif * (1 + markup) / usd_o, -1)  # destination price quoted in USD
        revenue = sale_usd * usd_s

        usd_c = asof_rate(fx["USD"], release)
        border_fee = float(d.border_fee_usd_assumed) * usd_c
        rects_fees = 0.0
        if flow == "transit_sct_rects":
            rects_fees = (RECTS_FEE_USD + (TRANSIT_BOND_USD if d.corridor_regime == "transit_bond_RECTS" else 0.0)) * usd_c
        haulage = (HAULAGE_USD_PER_DAY * t_days + rng.uniform(*HAULAGE_USD_BASE)) * usd_c
        if flow == "cleared_reexport_assumed":
            duties, drawback = float(v.duties), float(v.duties) * REEXPORT_DRAWBACK_PCT
        else:
            duties, drawback = 0.0, 0.0
        fx_gl = invoice * (fx_o - fx_c) + sale_usd * (usd_s - usd_o)
        net = revenue - purchase_cost - port_clearing - rects_fees - border_fee - haulage - duties + drawback

        dccy = d.currency_code
        dest_rate = (usd_s if dccy == "USD" else asof_rate(fx[DEST_FX_NAMES[dccy]], sale) if dccy in DEST_FX_NAMES else None)
        rows.append(dict(
            deal_id=f"TRD-{i:04d}", vehicle_id=v.vehicle_id, flow_type=flow, dest_country=country,
            order_date=order, mombasa_arrival_date=arrive, mombasa_release_date=release, sale_date=sale,
            mombasa_dwell_days=dwell, transit_days=t_days,
            rects_seal_id=(f"RECTS-{rng.integers(10**7, 10**8)}" if flow == "transit_sct_rects" and d.rects_required else None),
            age_years=age, invoice_ccy=ccy, invoice_amount=invoice, fx_order_rate=round(fx_o, 4), fx_clearance_rate=round(fx_c, 4),
            customs_value_cif_kes=round(float(v.cif), 2), purchase_cost_kes=round(purchase_cost, 2),
            port_clearing_kes=round(port_clearing, 2), rects_transit_fees_kes=round(rects_fees, 2),
            border_fee_kes=round(border_fee, 2), haulage_kes=round(haulage, 2),
            kenya_duties_kes=round(duties, 2), assumed_duty_drawback_kes=round(drawback, 2),
            sale_price_usd=sale_usd, fx_usd_order_rate=round(usd_o, 4), fx_usd_sale_rate=round(usd_s, 4),
            sale_price_kes=round(revenue, 2), fx_gain_loss_kes=round(fx_gl, 2), net_margin_kes=round(net, 2),
            dest_ccy=dccy, dest_ccy_kes_rate=None if dest_rate is None else round(dest_rate, 6),
            is_assumed=flow == "cleared_reexport_assumed", rule_verified=False, is_simulated=True))
    df = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"[SIMULATED] wrote {len(df)} deals to {OUT.relative_to(ROOT)}")
    print(df.groupby(["dest_country", "flow_type"]).size().to_string())


if __name__ == "__main__":
    main()
