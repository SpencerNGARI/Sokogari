"""Generate calibrated synthetic yard data (is_simulated = true) into data/simulated/."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import config as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "warehouse" / "sokogari.duckdb"
OUT = ROOT / "data" / "simulated"


def load_inputs():
    con = duckdb.connect(str(DB), read_only=True)
    lo, hi = C.POOL_CRSP_RANGE
    pool = con.execute(f"""
        select m.vehicle_id, m.age_years, m.route_code, m.crsp_kes, m.base_value_kes, m.landed_cost_kes
        from marts.fct_landed_cost_reference m
        join staging.stg_kra_crsp_vehicles v using (vehicle_id)
        where v.crsp_kes is not null and v.engine_cc is not null
          and v.crsp_kes between {lo} and {hi} and v.engine_cc <= {C.POOL_MAX_ENGINE_CC}
        order by m.vehicle_id, m.route_code, m.age_years   -- fixed order => reproducible sampling
    """).df()
    fx = con.execute("""select rate_date, currency_code, kes_per_unit
        from staging.stg_cbk_fx_rates where currency_code in ('USD','JPY') order by rate_date""").df()
    seas = con.execute("""select month(month_date) as m, sum(registrations) as n
        from staging.stg_knbs_monthly_registrations where not is_total_row group by 1""").df()
    con.close()
    fx["rate_date"] = pd.to_datetime(fx["rate_date"])
    w = np.zeros(13)
    for m, n in zip(seas.m, seas.n):
        w[int(m)] = n
    w = w / w[1:].mean()  # mean 1 over the 12 months
    return pool, {c: g.set_index("rate_date")["kes_per_unit"].sort_index() for c, g in fx.groupby("currency_code")}, w


def fx_rate(series: dict, ccy: str, d: date) -> float | None:
    """Last published CBK rate on or before d (KES = 1)."""
    if ccy == "KES":
        return 1.0
    s = series[ccy]
    ts = pd.Timestamp(d)
    if ts < s.index[0] or d > C.AS_OF_DATE:
        return None if d > C.AS_OF_DATE else float(s.iloc[0])
    return float(s.loc[:ts].iloc[-1])


def pick(rng, mix: dict):
    keys = list(mix)
    p = np.array([mix[k] for k in keys], dtype=float)
    return keys[rng.choice(len(keys), p=p / p.sum())]


def add_months(d: date, k: int) -> date:
    return (pd.Timestamp(d) + pd.DateOffset(months=k)).date()


def main() -> None:
    rng = np.random.default_rng(C.SEED)
    pool, fx, seas = load_inputs()
    ages, age_p = list(C.AGE_YEARS_WEIGHTS), np.array(list(C.AGE_YEARS_WEIGHTS.values()))
    pool = pool.assign(w=np.exp(-pool.crsp_kes / C.POOL_PRICE_DECAY_KES))
    pool_idx = {}  # (route, age) -> frame
    for (r, a), g in pool.groupby(["route_code", "age_years"]):
        pool_idx[(r, a)] = g.reset_index(drop=True)

    days = pd.date_range(C.START_DATE, C.END_DATE).date
    day_w = np.array([seas[d.month] for d in days])
    day_w = day_w / day_w.sum()

    acq_rows, sale_rows, pay_rows = [], [], []
    for i in range(1, C.N_ACQUISITIONS + 1):
        route = pick(rng, C.ROUTE_MIX)
        age = int(rng.choice(ages, p=age_p / age_p.sum()))
        g = pool_idx[(route, age)]
        v = g.iloc[rng.choice(len(g), p=(g.w / g.w.sum()).values)]
        order_date = days[rng.choice(len(days), p=day_w)]
        lead = int(rng.integers(C.LEAD_DAYS[route][0], C.LEAD_DAYS[route][1] + 1))
        arrival = order_date + timedelta(days=lead)
        ccy = C.ROUTE_CCY[route]
        fx_o = fx_rate(fx, ccy, order_date)
        fx_c = fx_rate(fx, ccy, arrival)  # None while still in transit after AS_OF_DATE
        if route in C.IMPORTED_ROUTES:
            inv_kes = v.base_value_kes * rng.uniform(*C.INVOICE_SHARE_RANGE)
            amt = inv_kes / fx_o
            amt = round(amt, -1) if ccy == "USD" else round(amt, -3)
            fx_adj = (fx_c / fx_o) if fx_c else 1.0
        else:
            amt = round(v.base_value_kes * rng.uniform(*C.LOCAL_PRICE_NOISE), -3)
            fx_adj = 1.0
        if route == "consignment":
            logbook = "owner_name"
        elif route == "local_trade_in":
            logbook = "pending_transfer" if rng.random() < C.LOGBOOK_PENDING_TRANSFER_P else "in_yard_name"
        elif fx_c is None:
            logbook = "in_transit"
        else:
            logbook = "pending_registration" if rng.random() < C.LOGBOOK_PENDING_REG_P else "in_yard_name"
        acq_id = f"ACQ-{i:04d}"
        mfg_year = order_date.year - age
        acq_rows.append(dict(acq_id=acq_id, vehicle_id=v.vehicle_id, acq_mode=route, mfg_year=mfg_year,
                             order_date=order_date, arrival_date=arrival, invoice_ccy=ccy, invoice_amount=amt,
                             fx_order_rate=round(fx_o, 4), fx_clearance_rate=None if fx_c is None else round(fx_c, 4),
                             logbook_status=logbook, is_simulated=True))

        # ---- sale ----
        if fx_c is None:
            continue  # vehicle not yet arrived
        pmode = pick(rng, C.PAYMENT_MIX)
        if pmode == "order_on_demand" and route not in C.IMPORTED_ROUTES:
            pmode = pick(rng, {k: p for k, p in C.PAYMENT_MIX.items() if k != "order_on_demand"})
        if pmode == "order_on_demand":
            dts = int(rng.integers(C.ON_DEMAND_DAYS[0], C.ON_DEMAND_DAYS[1] + 1))
        else:
            med, sig = C.DAYS_TO_SALE[route]
            cand = np.maximum(1, np.round(rng.lognormal(np.log(med), sig, C.SEASONALITY_CANDIDATES))).astype(int)
            cw = np.array([seas[(arrival + timedelta(days=int(c))).month] for c in cand])
            dts = int(cand[rng.choice(len(cand), p=cw / cw.sum())])
        sale_date = arrival + timedelta(days=dts)
        if sale_date > C.AS_OF_DATE:
            continue  # still in stock
        landed = v.landed_cost_kes + (v.base_value_kes * (fx_adj - 1.0))
        if route == "consignment":
            price = landed * (1 + rng.uniform(*C.CONSIGNMENT_COMMISSION))
        else:
            margin = float(np.clip(rng.normal(C.MARGIN_MEAN, C.MARGIN_SD), C.MARGIN_MIN, C.MARGIN_MAX))
            price = landed * (1 + margin)
        price = float(round(price / 5000) * 5000)

        if pmode == "cash_full":
            dep_p, tenor = 1.0, 0
        elif pmode == "hire_purchase":
            dep_p, tenor = rng.uniform(*C.HP_DEPOSIT_RANGE), int(rng.integers(C.HP_TENOR_RANGE[0], C.HP_TENOR_RANGE[1] + 1))
        elif pmode == "bank_sacco_finance":
            dep_p, tenor = rng.uniform(*C.BANK_DEPOSIT_RANGE), int(rng.integers(C.BANK_TENOR_RANGE[0], C.BANK_TENOR_RANGE[1] + 1))
        elif pmode == "layby":
            dep_p, tenor = rng.uniform(*C.LAYBY_DEPOSIT_RANGE), int(rng.integers(C.LAYBY_TENOR_RANGE[0], C.LAYBY_TENOR_RANGE[1] + 1))
        elif pmode == "trade_in_top_up":
            dep_p, tenor = rng.uniform(*C.TOPUP_DEPOSIT_RANGE), 1
        else:
            dep_p, tenor = rng.uniform(*C.ONDEMAND_DEPOSIT_RANGE), 1
        deposit = float(round(price * dep_p / 1000) * 1000) if pmode != "cash_full" else price
        financed = price - deposit
        sale_id = f"SALE-{len(sale_rows) + 1:04d}"
        sale_rows.append(dict(sale_id=sale_id, acq_id=acq_id, sale_date=sale_date, days_to_sale=dts,
                              payment_mode=pmode, sale_price_kes=price, deposit_kes=deposit,
                              financed_amount_kes=financed, tenor_months=tenor, is_simulated=True))
        if pmode == "cash_full":
            continue

        # ---- instalment schedule ----
        sched = []  # (no, due_date, amount)
        if pmode in ("hire_purchase", "layby"):
            total = financed * (1 + C.HP_MONTHLY_MARKUP * tenor) if pmode == "hire_purchase" else financed
            inst = round(total / tenor, 2)
            sched = [(k, add_months(sale_date, k), inst) for k in range(1, tenor + 1)]
        elif pmode == "bank_sacco_finance":
            sched = [(1, sale_date + timedelta(days=int(rng.integers(C.BANK_DISBURSE_DAYS[0], C.BANK_DISBURSE_DAYS[1] + 1))), financed)]
        elif pmode == "trade_in_top_up":
            sched = [(1, sale_date + timedelta(days=C.TOPUP_DUE_DAYS), financed)]
        else:
            sched = [(1, sale_date + timedelta(days=C.ONDEMAND_DUE_DAYS), financed)]

        if pmode in ("hire_purchase", "layby"):
            rc = pick(rng, {k: b["share"] for k, b in C.RISK_BANDS.items()})
            b = C.RISK_BANDS[rc]
            p_late, p_miss = b["p_late"], b["p_missed"]
            default_at = None
            if rng.random() < b["p_default"]:
                default_at = int(rng.integers(2, tenor + 1)) if tenor >= 2 else 1
        elif pmode == "bank_sacco_finance":
            p_late, p_miss, default_at = C.BANK_P_LATE, C.BANK_P_MISSED, None
        else:
            p_late, p_miss, default_at = C.SINGLE_P_LATE, C.SINGLE_P_MISSED, None

        for no, due, amt_due in sched:
            if due > C.AS_OF_DATE:
                continue  # not yet due: not observed
            mix = C.CHANNEL_MIX[pmode]
            ch = pick(rng, mix)
            if ch == "mpesa" and amt_due > C.MPESA_TXN_CAP_KES:
                ch = "bank"
            u = rng.random()
            defaulted = default_at is not None and no >= default_at
            paid_date, paid_amt = None, 0.0
            if defaulted or u < p_miss:
                status, dpd = "missed", (C.AS_OF_DATE - due).days
            elif u < p_miss + p_late:
                delay = int(rng.integers(C.LATE_DELAY_RANGE[0], C.LATE_DELAY_RANGE[1] + 1))
                pd_ = due + timedelta(days=delay)
                if pd_ > C.AS_OF_DATE:   # still outstanding and late
                    status, dpd = "late", (C.AS_OF_DATE - due).days
                else:
                    status, dpd, paid_date, paid_amt = "late", delay, pd_, amt_due
            else:
                delay = int(rng.integers(-2, C.GRACE_DAYS + 1))
                paid_date, paid_amt, dpd, status = due + timedelta(days=delay), amt_due, max(0, delay), "on_time"
            pay_rows.append(dict(payment_id=f"PAY-{len(pay_rows) + 1:06d}", sale_id=sale_id, instalment_no=no,
                                 due_date=due, paid_date=paid_date, amount_due_kes=round(amt_due, 2),
                                 amount_paid_kes=round(paid_amt, 2), payment_channel=ch, days_past_due=dpd,
                                 payment_status=status, is_simulated=True))

    OUT.mkdir(parents=True, exist_ok=True)
    acq, sales, pays = pd.DataFrame(acq_rows), pd.DataFrame(sale_rows), pd.DataFrame(pay_rows)
    acq.to_csv(OUT / "sim_acquisitions.csv", index=False)
    sales.to_csv(OUT / "sim_sales.csv", index=False)
    pays.to_csv(OUT / "sim_payments.csv", index=False)
    print(f"sim_acquisitions={len(acq)} sim_sales={len(sales)} sim_payments={len(pays)}")


if __name__ == "__main__":
    main()
