select
    payment_id,
    sale_id,
    cast(instalment_no as integer) as instalment_no,
    cast(due_date as date) as due_date,
    cast(paid_date as date) as paid_date,
    cast(amount_due_kes as double) as amount_due_kes,
    cast(amount_paid_kes as double) as amount_paid_kes,
    payment_channel,
    cast(days_past_due as integer) as days_past_due,
    payment_status,
    is_simulated
from {{ source('raw_sim', 'sim_payments') }}
