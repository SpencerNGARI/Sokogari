-- One row per tax_code: the rate effective on the as-of date.
{% set as_of = "date '" ~ var('as_of_date') ~ "'" if var('as_of_date', none) else "current_date" %}
select
    tax_code, rate, base_rule, effective_from, effective_to, source_type, verified_flag,
    {{ as_of }} as as_of_date
from {{ ref('seed_kra_tax_rates') }}
where effective_from <= {{ as_of }}
  and (effective_to is null or effective_to >= {{ as_of }})
qualify row_number() over (partition by tax_code order by effective_from desc) = 1
