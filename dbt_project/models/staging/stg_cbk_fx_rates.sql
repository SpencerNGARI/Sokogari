select
    cast(rate_date as date) as rate_date,
    -- ISO code for USD/JPY; other currencies fall back to upper-cased name so the key stays unique
    coalesce(currency_code, upper(trim(currency_name))) as currency_code,
    trim(currency_name) as currency_name,
    is_target_currency,
    cast(quoted_rate_kes as double) as quoted_rate_kes,
    quote_units,
    cast(kes_per_unit as double) as kes_per_unit,
    needs_manual_confirmation,
    source_file
from {{ source('raw', 'cbk_fx_rates') }}
