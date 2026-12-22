select
    sale_id,
    acq_id,
    cast(sale_date as date) as sale_date,
    cast(days_to_sale as integer) as days_to_sale,
    payment_mode,
    cast(sale_price_kes as double) as sale_price_kes,
    cast(deposit_kes as double) as deposit_kes,
    cast(financed_amount_kes as double) as financed_amount_kes,
    cast(tenor_months as integer) as tenor_months,
    is_simulated
from {{ source('raw_sim', 'sim_sales') }}
