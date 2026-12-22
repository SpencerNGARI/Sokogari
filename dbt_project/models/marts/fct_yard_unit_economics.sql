-- One row per simulated acquisition. Landed cost = indicative reference landed cost
-- (closest age band, same vehicle_id and route) adjusted for the FX move on the invoice.
{% set as_of = "date '" ~ var('sim_as_of_date', '2026-12-22') ~ "'" %}
with acq as (
    select *, extract(year from order_date) - mfg_year as age_at_order
    from {{ ref('stg_sim_acquisitions') }}
),
ref_match as (
    select
        a.acq_id,
        r.age_years as ref_age_years,
        r.landed_cost_kes as ref_landed_cost_kes
    from acq a
    join {{ ref('fct_landed_cost_reference') }} r
        on r.vehicle_id = a.vehicle_id and r.route_code = a.acq_mode
    qualify row_number() over (
        partition by a.acq_id order by abs(r.age_years - a.age_at_order), r.age_years) = 1
),
base as (
    select
        a.acq_id, a.vehicle_id, a.acq_mode, a.mfg_year, a.age_at_order,
        a.order_date, a.arrival_date, a.transit_days, a.logbook_status,
        a.invoice_ccy, a.invoice_amount, a.fx_order_rate, a.fx_clearance_rate,
        m.ref_age_years,
        m.ref_landed_cost_kes,
        coalesce(a.fx_gain_loss_kes, 0) as fx_gain_loss_kes,
        m.ref_landed_cost_kes - coalesce(a.fx_gain_loss_kes, 0) as landed_cost_kes,
        s.sale_id, s.sale_date, s.days_to_sale, s.payment_mode, s.sale_price_kes,
        s.sale_id is not null as is_sold,
        case when s.sale_id is not null then s.days_to_sale
             when a.arrival_date <= {{ as_of }} then date_diff('day', a.arrival_date, {{ as_of }}) end as days_in_stock
    from acq a
    left join ref_match m using (acq_id)
    left join {{ ref('stg_sim_sales') }} s using (acq_id)
)
select
    *,
    sale_price_kes - landed_cost_kes as gross_margin_kes,
    (sale_price_kes - landed_cost_kes) / nullif(sale_price_kes, 0) as gross_margin_pct,
    coalesce(days_in_stock > 60, false) as is_over_60_days,
    coalesce(days_in_stock > 90, false) as is_over_90_days,
    true as is_simulated
from base
