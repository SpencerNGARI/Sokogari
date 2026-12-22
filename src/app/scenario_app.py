"""Sokogari scenario & showcase app.   Run:  .venv/Scripts/streamlit run src/app/scenario_app.py

Reads data/warehouse/sokogari.duckdb read-only. All yard and transit figures are SIMULATED; tax rates,
fees and destination duties are unverified assumptions.
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

sys.path.insert(0, str(Path(__file__).parent))
from kra_formula import AURIS, auris_check, calc_duties  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "warehouse" / "sokogari.duckdb"
DEFAULT_DUCKDB_URL = "https://github.com/SpencerNGARI/Sokogari/releases/download/v1.0.0-data/sokogari.duckdb"
FINANCED = ("hire_purchase", "bank_sacco_finance", "layby")
# Palette: slate = baseline, blue / amber = scenario or shocked, red ONLY for negative margins and defaults
C_BASE, C_BLUE, C_AMBER, C_NEG, C_MUTED = "#0F172A", "#2563EB", "#D97706", "#DC2626", "#94A3B8"
FLOW_COLORS = {"transit_sct_rects": C_BASE, "cleared_reexport_assumed": C_BLUE}
BANNER = ("Simulated yard & transit data calibrated to real KRA CRSP (July 2025), CBK FX (2024–2026) & KNBS "
          "registrations. Tax rates & destination duties are unverified assumptions.")

st.set_page_config(page_title="Sokogari", layout="wide", initial_sidebar_state="collapsed")
st.markdown("""
<style>
.block-container {padding-top: 1rem; max-width: 1400px;}
.banner {background:#FFFFFF; border:1px solid #E2E8F0; border-left:3px solid #0F172A; padding:.55rem .9rem;
         border-radius:4px; font-size:.9rem; margin-bottom:.8rem;}
.kpi, [data-testid="stMetric"] {background:#FFFFFF; border:1px solid #E2E8F0; border-radius:6px; padding:.7rem .9rem;}
.kpi .l {font-size:.72rem; color:#475569; text-transform:uppercase; letter-spacing:.04em;}
.kpi .v {font-size:1.5rem; font-weight:600; line-height:1.3;}
.badge {display:inline-block; font-size:.78rem; padding:.12rem .6rem; border-radius:999px;
        border:1px solid #E2E8F0; background:#FFFFFF; color:#334155;}
.badge.ok {border-color:#2563EB; color:#1E40AF;} .badge.bad {border-color:#DC2626; color:#B91C1C;}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- data access (read-only)
# ---------------------------------------------------------------- warehouse download (e.g. Streamlit Cloud)
def warehouse_url() -> str:
    """DUCKDB_URL from Streamlit secrets, then the environment, then the default GitHub Release asset."""
    try:
        url = st.secrets.get("DUCKDB_URL")
    except Exception:           # no secrets file configured
        url = None
    return url or os.getenv("DUCKDB_URL") or DEFAULT_DUCKDB_URL


@st.cache_resource
def _download_lock() -> threading.Lock:
    return threading.Lock()     # one download at a time across concurrent sessions


def download_warehouse(url: str) -> None:
    """Download to a temp file in the same folder, check it looks like DuckDB, then rename atomically."""
    DB.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = None
    try:
        with _download_lock():
            if DB.exists():
                return
            req = urllib.request.Request(url, headers={"User-Agent": "sokogari-app"})
            with urllib.request.urlopen(req, timeout=120) as resp, tempfile.NamedTemporaryFile(
                    dir=DB.parent, prefix="sokogari_", suffix=".part", delete=False) as tmp:
                tmp_name = tmp.name
                while chunk := resp.read(1024 * 1024):
                    tmp.write(chunk)
            with open(tmp_name, "rb") as f:
                header = f.read(16)
            if len(header) < 16 or header[8:12] != b"DUCK":
                raise ValueError("downloaded file is not a DuckDB database")
            os.replace(tmp_name, DB)   # atomic: a partial download never becomes sokogari.duckdb
            tmp_name = None
    finally:
        if tmp_name and os.path.exists(tmp_name):
            os.remove(tmp_name)


@st.cache_resource
def get_con() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DB), read_only=True)


@st.cache_data(show_spinner=False)
def q(sql: str) -> pd.DataFrame:
    return get_con().cursor().execute(sql).df()   # a cursor per call keeps Streamlit threads safe


def pct(x: float | None, d: int = 1) -> str:
    return "n/a" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def kes(x: float | None) -> str:
    return "n/a" if x is None or pd.isna(x) else f"KSh {x:,.0f}"


def kpi(col, label: str, value: str) -> None:
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div></div>',
                 unsafe_allow_html=True)


PM_SHORT = {"cash_full": "Cash", "hire_purchase": "Hire purchase", "bank_sacco_finance": "Bank/Sacco",
            "trade_in_top_up": "Trade-in", "layby": "Layby", "order_on_demand": "On demand"}
ROUTE_SHORT = {"direct_import": "Direct import", "jp_auction": "JP auction", "local_trade_in": "Local trade-in",
               "consignment": "Consignment"}


def style_fig(fig: go.Figure, height: int = 400, tall_bottom: bool = False) -> go.Figure:
    """Shared Plotly layout: no embedded title (rendered above the chart), legend below, explicit margins.

    tall_bottom=True is for angled / multi-level x tick labels: bottom margin 100 -> 150 and the legend is
    anchored to the bottom of the figure (not the plot area) so it cannot collide with the tick labels.
    """
    legend = dict(orientation="h", yanchor="top", y=-0.22, xanchor="center", x=0.5, title_text="")
    if tall_bottom:
        legend.update(yref="container", yanchor="bottom", y=0.0)
    fig.update_layout(
        template="plotly_white", height=height, title_text="", font=dict(size=12),
        margin=dict(l=40, r=20, t=30, b=150 if tall_bottom else 85), legend=legend)
    fig.update_xaxes(title_standoff=12, automargin=True)
    fig.update_yaxes(title_standoff=12, automargin=True)
    return fig


def show_chart(title: str, fig: go.Figure, height: int = 400, tall_bottom: bool = False, container=st) -> None:
    """Chart title as Markdown above the chart; the figure itself carries no title."""
    container.markdown(f"**{title}**")
    container.plotly_chart(style_fig(fig, height, tall_bottom), width="stretch")


# ---------------------------------------------------------------- header
st.title("Sokogari")
st.caption("East African car yard trade intelligence — scenario & showcase")
st.markdown(f'<div class="banner">{BANNER}</div>', unsafe_allow_html=True)

if not DB.exists():
    url = warehouse_url()
    try:
        with st.spinner("Downloading Sokogari warehouse..."):
            download_warehouse(url)
    except Exception as exc:
        st.error(f"Could not download the warehouse from {url}\n\n{type(exc).__name__}: {exc}\n\n"
                 f"Fix: publish `sokogari.duckdb` as a GitHub Release asset and set `DUCKDB_URL` (Streamlit secrets "
                 f"or environment variable) to its URL, or build it locally at `{DB.relative_to(ROOT)}` "
                 "(see the README Quickstart).")
        st.stop()
    if not DB.exists():
        st.error(f"Warehouse still missing at {DB.relative_to(ROOT)} after download.")
        st.stop()

tab1, tab2, tab3, tab4 = st.tabs(["Executive Overview", "KRA Tax & Duty Simulator", "FX Sensitivity",
                                  "Transit & Credit Risk"])

# ================================================================ 1. Executive overview
with tab1:
    ue = q("""select count(*) as total_units, count(*) filter (where is_sold) as sold_units,
                     avg(landed_cost_kes) as avg_landed, avg(gross_margin_pct) as avg_gm,
                     count(*) filter (where not is_sold and is_over_90_days) as aged90
              from marts.fct_yard_unit_economics""").iloc[0]
    rc = q(f"""select avg(is_default_90plus::int) as dr, count(*) as n
               from marts.fct_customer_receivables where payment_mode in {FINANCED}""").iloc[0]
    cols = st.columns(6)
    kpi(cols[0], "Total units", f"{int(ue.total_units):,}")
    kpi(cols[1], "Sold units", f"{int(ue.sold_units):,}")
    kpi(cols[2], "Avg landed cost", kes(ue.avg_landed))
    kpi(cols[3], "Avg gross margin", pct(ue.avg_gm))
    kpi(cols[4], "Stock aged >90 days", f"{int(ue.aged90):,}")
    kpi(cols[5], "90+ DPD default (financed)", pct(rc.dr))
    st.caption(f"Financed = hire purchase, bank/sacco finance, layby ({int(rc.n)} sales). "
               "Average gross margin is the simple mean over sold units.")

    mart = q("select * from marts.mart_route_payment_summary order by acq_mode, payment_mode")
    # two-level category axis (route above payment mode) keeps tick labels short; hover shows full names
    x = [mart.acq_mode.map(ROUTE_SHORT), mart.payment_mode.map(PM_SHORT)]
    hover = mart.acq_mode + " / " + mart.payment_mode
    fig = go.Figure()
    fig.add_bar(x=x, y=mart.avg_gross_margin_pct, name="Avg gross margin %", marker_color=C_BASE,
                customdata=list(zip(hover, mart.unit_count)),
                hovertemplate="%{customdata[0]}<br>margin %{y:.1%}<br>%{customdata[1]} units<extra></extra>")
    fig.add_bar(x=x, y=mart.default_rate, name="Default rate (90+ DPD)", marker_color=C_NEG,
                customdata=list(zip(hover, mart.unit_count)),
                hovertemplate="%{customdata[0]}<br>default %{y:.1%}<br>%{customdata[1]} units<extra></extra>")
    fig.update_layout(barmode="group", yaxis_tickformat=".0%")
    fig.update_xaxes(tickangle=-45)
    show_chart("Gross margin and default rate by route / payment mode", fig, 540, tall_bottom=True)

    def cell(a: str, p: str) -> pd.Series:
        return mart[(mart.acq_mode == a) & (mart.payment_mode == p)].iloc[0]

    fast, risky = cell("local_trade_in", "cash_full"), cell("direct_import", "hire_purchase")
    cash_di = cell("direct_import", "cash_full")
    st.info(
        f"**Quick takeaways (simulated).**  "
        f"local_trade_in + cash_full sells in {fast.avg_days_to_sale:.1f} days on average with no FX exposure "
        f"(FX gain/loss {kes(fast.avg_fx_gain_loss_kes)}).  "
        f"direct_import + hire_purchase has a {pct(risky.default_rate)} default rate versus "
        f"{pct(cash_di.default_rate)} for direct_import + cash_full, at a similar gross margin "
        f"({pct(risky.avg_gross_margin_pct)} vs {pct(cash_di.avg_gross_margin_pct)}).")

# ================================================================ 2. KRA tax & duty simulator
with tab2:
    ok, d_cif, d_tot = auris_check()
    badge = (f'<span class="badge {"ok" if ok else "bad"}">Formula check: '
             f'{"reproduces" if ok else "DOES NOT reproduce"} KRA 2017 Auris example — CIF 623,855.40 / duties '
             f'541,194.56 (delta {d_cif:+.4f} / {d_tot:+.4f} KSh)</span>')
    st.markdown(badge, unsafe_allow_html=True)
    st.write("")

    bands = q("select age_from_months, age_to_months, depreciation_pct from seeds.seed_crsp_depreciation_direct "
              "order by age_from_months")
    band_labels = [f"Over {int(r.age_from_months / 12)} up to {int(r.age_to_months / 12)} years ({r.depreciation_pct:.0%})"
                   for r in bands.itertuples()]
    band_dep = dict(zip(band_labels, bands.depreciation_pct))
    default_band = next(l for l in band_labels if "(40%)" in l)

    veh = q("""select p.vehicle_id, p.make, p.model, p.engine_cc, p.fuel, p.crsp_kes, p.excise_rate,
                      p.import_duty_rate, p.vat_rate, p.rdl_rate, p.idf_rate
               from intermediate.int_vehicle_tax_profile p order by p.make, p.model, p.crsp_kes""")
    veh["label"] = (veh.make + " " + veh.model + " | " + veh.engine_cc.map(lambda x: "n/a cc" if pd.isna(x) else f"{x:.0f} cc")
                    + " | " + veh.fuel.fillna("") + " | KSh " + veh.crsp_kes.map("{:,.0f}".format))

    src_col, band_col = st.columns([2, 1])
    mode = src_col.radio("Vehicle source", ["Toyota Auris 2017 worked example", "Pick a vehicle from CRSP (July 2025)"],
                         horizontal=True)
    band = band_col.selectbox("Age band (depreciation)", band_labels, index=band_labels.index(default_band))

    if mode.startswith("Toyota"):
        key, crsp = "auris", AURIS["crsp_kes"]
        base_rates = dict(import_duty=AURIS["import_duty_rate"], excise=AURIS["excise_rate"], vat=AURIS["vat_rate"],
                          rdl=AURIS["rdl_rate"], idf=AURIS["idf_rate"])
        st.caption("Worked example: CRSP KSh 2,355,704, 1800 cc petrol, 25% dealer margin, 40% depreciation.")
    else:
        pool = veh[veh.crsp_kes.notna()]
        pref = pool[(pool.make == "TOYOTA") & pool.engine_cc.between(1700, 1900) & (pool.fuel.isin(["GASOLINE", "PETROL"]))]
        idx = int(pool.index.get_loc(pref.index[0])) if len(pref) else 0
        label = st.selectbox("Vehicle (type to search)", pool.label.tolist(), index=idx)
        v = pool[pool.label == label].iloc[0]
        key, crsp = v.vehicle_id, float(v.crsp_kes)
        base_rates = dict(import_duty=float(v.import_duty_rate), excise=float(v.excise_rate), vat=float(v.vat_rate),
                          rdl=float(v.rdl_rate), idf=float(v.idf_rate))
        st.caption(f"CRSP KSh {crsp:,.0f}. Baseline rates are the dbt reference rates for this vehicle "
                   "(excise from fuel and engine size).")

    c1, c2, c3 = st.columns(3)
    margin = c1.slider("Dealer margin (stripped from CRSP)", 0.0, 0.50, 0.25, 0.01, format="%.2f", key=f"m_{key}")
    duty_min = min(0.25, base_rates["import_duty"])
    duty = c1.slider("Import duty rate", duty_min, 0.35, float(max(base_rates["import_duty"], duty_min)), 0.005,
                     format="%.3f", key=f"d_{key}")
    excise = c2.slider("Excise rate", 0.0, 0.35, float(min(base_rates["excise"], 0.35)), 0.005, format="%.3f", key=f"e_{key}")
    vat = c2.slider("VAT rate", 0.0, 0.25, float(base_rates["vat"]), 0.005, format="%.3f", key=f"v_{key}")
    rdl = c3.slider("RDL rate", 0.0, 0.05, float(base_rates["rdl"]), 0.0025, format="%.4f", key=f"r_{key}")
    idf = c3.slider("IDF rate", 0.0, 0.05, float(base_rates["idf"]), 0.0025, format="%.4f", key=f"i_{key}")

    base = calc_duties(crsp, 0.25, band_dep[default_band], base_rates["import_duty"], base_rates["excise"],
                       base_rates["vat"], base_rates["rdl"], base_rates["idf"])
    scen = calc_duties(crsp, margin, band_dep[band], duty, excise, vat, rdl, idf)

    table = pd.DataFrame({"Baseline (KSh)": base, "Scenario (KSh)": scen})
    table["Change (KSh)"] = table["Scenario (KSh)"] - table["Baseline (KSh)"]
    table["Change %"] = table["Change (KSh)"] / table["Baseline (KSh)"].replace(0, pd.NA)
    left, right = st.columns([1, 1.25])
    with left:
        st.markdown("**Baseline vs scenario**")
        st.dataframe(table.style.format({"Baseline (KSh)": "{:,.2f}", "Scenario (KSh)": "{:,.2f}",
                                         "Change (KSh)": "{:+,.2f}", "Change %": "{:+.1%}"}, na_rep="n/a"))
        st.caption("Baseline = 25% margin, 40% depreciation and the reference rates. Duties are on CIF; excise on "
                   "CIF + duty; VAT on CIF + duty + excise; RDL and IDF on CIF. Excludes clearing/port fees.")
    with right:
        parts = ["CIF (customs value)", "Import duty", "Excise", "VAT", "RDL", "IDF"]
        wf = go.Figure(go.Waterfall(
            x=["CIF", "Import duty", "Excise", "VAT", "RDL", "IDF", "Landed"], measure=["relative"] * 6 + ["total"],
            y=[scen[p] for p in parts] + [0], text=[f"{scen[p]:,.0f}" for p in parts] + [f"{scen['CIF + duties']:,.0f}"],
            textposition="outside", connector=dict(line=dict(color=C_MUTED)),
            increasing=dict(marker=dict(color=C_BLUE)), totals=dict(marker=dict(color=C_BASE))))
        wf.update_layout(showlegend=False, yaxis_tickformat=",")
        show_chart("Scenario build-up (KSh)", wf, 380, container=right)

    stack = go.Figure()
    for p, col in zip(parts, [C_BASE, C_BLUE, C_AMBER, "#64748B", "#93C5FD", "#FCD34D"]):
        stack.add_bar(y=["Baseline", "Scenario"], x=[base[p], scen[p]], name=p, orientation="h", marker_color=col)
    stack.update_layout(barmode="stack", xaxis_tickformat=",")
    show_chart("Composition: baseline vs scenario (KSh)", stack, 330)
    st.caption("Rates are unverified assumptions (seed_kra_tax_rates, verified_flag = false). Verify against the "
               "Gazette and iCMS before using any figure.")

# ================================================================ 3. FX sensitivity
with tab3:
    st.markdown("Apply a shock to the KES price of the foreign-currency invoice and see the effect on sold units.")
    c1, c2 = st.columns([1, 2])
    route = c1.radio("Sourcing route", ["direct_import (USD)", "jp_auction (JPY)"])
    route_code = route.split(" ")[0]
    shock = c2.slider("FX shock: change in KES per unit of foreign currency", -15, 25, 0, 1, format="%d%%") / 100

    u = q(f"""select acq_id, landed_cost_kes, sale_price_kes, invoice_amount, fx_clearance_rate
              from marts.fct_yard_unit_economics where is_sold and acq_mode = '{route_code}'""")
    u["invoice_kes"] = u.invoice_amount * u.fx_clearance_rate
    u["landed_shock"] = u.landed_cost_kes + u.invoice_kes * shock
    avg_l0, avg_l1 = u.landed_cost_kes.mean(), u.landed_shock.mean()
    gm0 = (u.sale_price_kes - u.landed_cost_kes).sum() / u.sale_price_kes.sum()
    gm1 = (u.sale_price_kes - u.landed_shock).sum() / u.sale_price_kes.sum()
    be0, be1 = avg_l0, avg_l1                       # break-even selling price = landed cost
    keep = avg_l1 / (1 - gm0)                         # price needed to hold the baseline margin %
    m = st.columns(4)
    m[0].metric("Avg landed cost", kes(avg_l1), f"{avg_l1 - avg_l0:+,.0f} KSh", delta_color="off")
    m[1].metric("Gross margin %", pct(gm1), f"{(gm1 - gm0) * 100:+.1f} pp", delta_color="off")
    m[2].metric("Break-even selling price (avg)", kes(be1), f"{be1 - be0:+,.0f} KSh", delta_color="off")
    m[3].metric("Price to hold baseline margin", kes(keep), f"{keep - u.sale_price_kes.mean():+,.0f} vs avg sale price", delta_color="off")
    st.caption(f"{len(u)} sold {route_code} units. Sale prices held fixed. The shock moves only the invoice "
               "(valued at the clearance rate); duties are kept at their reference values, so the true effect "
               "would be larger because customs value is also converted at the day's rate.")

    fxd = q("""select rate_date, currency_code, kes_per_unit from staging.stg_cbk_fx_rates
               where currency_code in ('USD', 'JPY') order by rate_date""")
    fxd["rate_date"] = pd.to_datetime(fxd.rate_date)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    usd, jpy = fxd[fxd.currency_code == "USD"], fxd[fxd.currency_code == "JPY"]
    fig.add_scatter(x=usd.rate_date, y=usd.kes_per_unit, name="KES per USD", line=dict(color=C_BASE), secondary_y=False)
    fig.add_scatter(x=jpy.rate_date, y=jpy.kes_per_unit, name="KES per JPY (quote / 100)", line=dict(color=C_BLUE),
                    secondary_y=True)
    fig.update_yaxes(title_text="KES per USD", secondary_y=False)
    fig.update_yaxes(title_text="KES per JPY", secondary_y=True, showgrid=False)
    show_chart("CBK daily rates", fig, 380)
    st.caption("JPY is quoted per 100 yen by CBK and divided by 100 here; confirm the quote convention.")

# ================================================================ 4. Transit & credit risk
with tab4:
    tr = q("select * from marts.mart_transit_flow_comparison order by dest_country, flow_type")
    countries = ["UG", "RW", "BI", "TZ", "SS", "DRC"]
    st.markdown("**Cross-border corridors (simulated deals).** Flow (b) assumes 70% of Kenyan duties are recoverable on "
                "re-export, an unverified rule. Destination duties are assumptions and are buyer-borne.")
    a, b = st.columns(2)
    f1 = go.Figure()
    for flow, name in [("transit_sct_rects", "Transit (SCT / RECTS)"), ("cleared_reexport_assumed", "Cleared re-export (assumed)")]:
        d = tr[tr.flow_type == flow].set_index("dest_country").reindex(countries)
        vals = d.avg_net_margin_pct
        hatch = "/" if flow == "cleared_reexport_assumed" else ""
        f1.add_bar(x=countries, y=vals, name=name, legendgroup=flow, showlegend=False,
                   marker=dict(color=[C_NEG if (pd.notna(v) and v < 0) else FLOW_COLORS[flow] for v in vals],
                               pattern_shape=hatch),
                   customdata=d.deals, hovertemplate="%{x}<br>%{y:.1%}<br>%{customdata} deals<extra></extra>")
        # empty marker trace: legend swatch (keeps the bar widths unchanged) shows the flow colour even when its first bar is negative (red)
        f1.add_scatter(x=[None], y=[None], mode="markers", name=name, legendgroup=flow,
                       marker=dict(symbol="square", size=11, color=FLOW_COLORS[flow]))
    f1.update_layout(barmode="group", yaxis_tickformat=".0%")
    show_chart("Average net margin % by corridor (red = negative; hatched = cleared re-export)", f1, 400, container=a)
    d = tr[tr.flow_type == "cleared_reexport_assumed"].set_index("dest_country").reindex(countries)
    f2 = go.Figure(go.Bar(x=countries, y=d.avg_breakeven_drawback_pct, marker_color=C_AMBER,
                          hovertemplate="%{x}<br>%{y:.0%}<extra></extra>"))
    f2.add_hline(y=0.70, line_dash="dash", line_color=C_BASE)
    f2.update_layout(yaxis_tickformat=".0%", showlegend=False)
    show_chart("Break-even duty drawback % (cleared re-export; dashed line = assumed 70% drawback)", f2, 400, container=b)
    st.caption("Break-even drawback: share of Kenyan duties that must be recovered for net margin to reach zero. "
               "Values above 100% mean the deal loses money even with full recovery. No transit deals to TZ are modelled.")

    st.divider()
    st.markdown("**Credit risk: margin after expected default loss**")
    lgd = st.slider("Loss given default (LGD)", 20, 90, 60, 5, format="%d%%") / 100
    rp = q("select payment_mode, sales_count, total_due_kes, default_rate from marts.fct_receivables_by_payment_mode")
    gmp = q("""select payment_mode, sum(gross_margin_kes) as gm_kes, sum(sale_price_kes) as sales_kes
               from marts.fct_yard_unit_economics where is_sold group by 1""")
    r = rp.merge(gmp, on="payment_mode")
    r["expected_loss_kes"] = r.default_rate * lgd * r.total_due_kes
    r["gm_pct"] = r.gm_kes / r.sales_kes
    r["net_pct"] = (r.gm_kes - r.expected_loss_kes) / r.sales_kes
    r = r.sort_values("net_pct", ascending=False)
    f3 = go.Figure()
    f3.add_bar(x=r.payment_mode.map(PM_SHORT), y=r.gm_pct, name="Gross margin %", marker_color=C_BASE)
    f3.add_bar(x=r.payment_mode.map(PM_SHORT), y=r.net_pct, name=f"After expected default loss (LGD {lgd:.0%})",
              marker_color=[C_NEG if v < 0 else C_BLUE for v in r.net_pct])
    f3.update_layout(barmode="group", yaxis_tickformat=".0%")
    show_chart("Margin before and after expected default loss", f3, 400)
    show = r[["payment_mode", "sales_count", "default_rate", "gm_pct", "net_pct", "expected_loss_kes"]].rename(columns={
        "payment_mode": "Payment mode", "sales_count": "Sales", "default_rate": "Default rate (90+ DPD)",
        "gm_pct": "Gross margin %", "net_pct": "Net margin %", "expected_loss_kes": "Expected loss (KSh)"})
    st.dataframe(show.style.format({"Default rate (90+ DPD)": "{:.1%}", "Gross margin %": "{:.1%}",
                                    "Net margin %": "{:.1%}", "Expected loss (KSh)": "{:,.0f}"}), hide_index=True)
    st.caption("Expected loss = default rate x LGD x total amount due. Hire-purchase markup income is excluded, so "
               "financed modes look worse than they would with that income. Illustrative, on simulated data.")
