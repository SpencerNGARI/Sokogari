select
    trim(vehicle_type) as vehicle_type,
    cast(strptime('01 ' || trim(period_label), '%d %b %Y') as date) as month_date,
    cast(registrations as integer) as registrations,
    is_provisional,
    lower(trim(vehicle_type)) = 'total' as is_total_row,
    source_file
from {{ source('raw', 'knbs_monthly_registrations') }}
