select
    trim(make) as make,
    trim(model) as model,
    trim(model_number) as model_number,
    upper(trim(transmission)) as transmission,
    cast(engine_capacity as integer) as engine_cc,
    cast(seating as integer) as seating,
    upper(trim(fuel)) as fuel,
    cast(crsp_kes as double) as crsp_kes,
    source_sheet,
    source_file
from {{ source('raw', 'kra_crsp_motorcycles') }}
