select
    source_file,
    sheet_name as source_sheet,
    row_index,
    {% for i in range(0, 17) %}
    trim(cast(c{{ '%02d' % i }} as varchar)) as c{{ '%02d' % i }}{{ "," if not loop.last }}
    {% endfor %}
from {{ source('raw', 'kra_depreciation_schedules') }}
