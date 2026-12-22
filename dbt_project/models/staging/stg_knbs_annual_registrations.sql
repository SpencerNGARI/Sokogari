select
    trim(vehicle_type) as vehicle_type,
    cast(regexp_extract(period_label, '(\d{4})', 1) as integer) as year,
    cast(registrations as integer) as registrations,
    is_provisional,
    lower(vehicle_type) like '%total%' as is_total_row,
    source_file
from {{ source('raw', 'knbs_annual_registrations') }}
