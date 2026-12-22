-- Portfolio roll-up of fct_customer_receivables by payment_mode.
select
    payment_mode,
    count(*) as sales_count,
    sum(total_due_kes) as total_due_kes,
    sum(total_collected_kes) as total_collected_kes,
    sum(arrears_kes) as arrears_kes,
    max(max_dpd) as max_dpd,
    count(*) filter (where is_default_90plus) as default_90plus_count,
    avg(is_default_90plus::int) as default_rate,
    100.0 * sum(total_collected_kes) / nullif(sum(total_due_kes), 0) as collection_rate_pct
from {{ ref('fct_customer_receivables') }}
group by 1
