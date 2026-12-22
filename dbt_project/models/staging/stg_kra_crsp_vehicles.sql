with src as (
    select * from {{ source('raw', 'kra_crsp_vehicles') }}
)
select
    -- deterministic key: content hash + duplicate sequence (source has no id)
    md5(concat_ws('|', make, model, model_number, transmission, drive_configuration, engine_capacity, body_type, fuel, crsp_kes))
        || '-' || cast(row_number() over (partition by md5(concat_ws('|', make, model, model_number, transmission, drive_configuration, engine_capacity, body_type, fuel, crsp_kes))) as varchar) as vehicle_id,
    trim(make) as make,
    trim(model) as model,
    trim(model_number) as model_number,
    upper(trim(transmission)) as transmission,
    upper(trim(drive_configuration)) as drive_configuration,
    engine_capacity,
    -- engine_cc: plain numbers or "NNNNcc" only; NULL for kWh / EV
    case
        when lower(engine_capacity) like '%kwh%' then null
        else try_cast(try_cast(nullif(regexp_extract(trim(engine_capacity), '^(\d+(?:\.\d+)?)\s*(?:cc)?$', 1), '') as double) as integer)
    end as engine_cc,
    case
        when lower(engine_capacity) like '%kwh%'
            then try_cast(nullif(regexp_extract(lower(engine_capacity), '(\d+(?:\.\d+)?)\s*kwh', 1), '') as double)
    end as battery_kwh,
    upper(trim(body_type)) as body_type,
    try_cast(gvw as double) as gvw_kg,
    try_cast(seating as integer) as seating,
    upper(trim(fuel)) as fuel,
    cast(crsp_kes as double) as crsp_kes,
    source_sheet,
    source_file
from src
