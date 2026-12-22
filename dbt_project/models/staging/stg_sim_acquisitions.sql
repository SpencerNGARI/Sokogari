select
    acq_id,
    vehicle_id,
    acq_mode,
    mfg_year,
    cast(order_date as date) as order_date,
    cast(arrival_date as date) as arrival_date,
    date_diff('day', cast(order_date as date), cast(arrival_date as date)) as transit_days,
    invoice_ccy,
    cast(invoice_amount as double) as invoice_amount,
    cast(fx_order_rate as double) as fx_order_rate,
    cast(fx_clearance_rate as double) as fx_clearance_rate,
    -- Gain when the KES cost of the invoice is lower at clearance than at order (KES-denominated invoices: 0).
    -- NULL while the unit is still in transit (no clearance rate yet).
    case when fx_clearance_rate is not null
         then cast(invoice_amount as double) * (fx_order_rate - fx_clearance_rate) end as fx_gain_loss_kes,
    logbook_status,
    is_simulated
from {{ source('raw_sim', 'sim_acquisitions') }}
