-- One row per sale. Sales with no instalments (cash_full) have zero due and null collection rate.
with pay as (
    select
        sale_id,
        count(*) as instalments_due,
        sum(amount_due_kes) as total_due_kes,
        sum(amount_paid_kes) as total_collected_kes,
        max(days_past_due) as max_dpd,
        count(*) filter (where payment_status = 'missed') as instalments_missed,
        count(*) filter (where payment_status = 'late') as instalments_late
    from {{ ref('stg_sim_payments') }}
    group by 1
)
select
    s.sale_id,
    s.acq_id,
    a.acq_mode,
    a.vehicle_id,
    s.payment_mode,
    s.sale_date,
    s.sale_price_kes,
    coalesce(p.instalments_due, 0) as instalments_due,
    coalesce(p.total_due_kes, 0) as total_due_kes,
    coalesce(p.total_collected_kes, 0) as total_collected_kes,
    coalesce(p.total_due_kes, 0) - coalesce(p.total_collected_kes, 0) as arrears_kes,
    coalesce(p.max_dpd, 0) as max_dpd,
    coalesce(p.max_dpd, 0) >= 90 as is_default_90plus,
    coalesce(p.instalments_missed, 0) as instalments_missed,
    coalesce(p.instalments_late, 0) as instalments_late,
    100.0 * p.total_collected_kes / nullif(p.total_due_kes, 0) as collection_rate_pct,
    true as is_simulated
from {{ ref('stg_sim_sales') }} s
join {{ ref('stg_sim_acquisitions') }} a using (acq_id)
left join pay p using (sale_id)
