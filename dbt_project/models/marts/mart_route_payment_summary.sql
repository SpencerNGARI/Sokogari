-- Sold units only, by (acq_mode, payment_mode).
select
    u.acq_mode,
    u.payment_mode,
    count(*) as unit_count,
    avg(u.landed_cost_kes) as avg_landed_cost_kes,
    avg(u.gross_margin_pct) as avg_gross_margin_pct,
    avg(u.days_to_sale) as avg_days_to_sale,
    avg(u.fx_gain_loss_kes) as avg_fx_gain_loss_kes,
    avg(r.is_default_90plus::int) as default_rate
from {{ ref('fct_yard_unit_economics') }} u
join {{ ref('fct_customer_receivables') }} r using (sale_id)
where u.is_sold
group by 1, 2
