-- Maps each CRSP vehicle to its fuel group and the applicable duty / excise tax codes + rates.
with v as (
    select
        *,
        case
            when battery_kwh is not null or fuel in ('ELECTRIC', 'ELECCTRIC', 'ELECTRIC(EV)') or engine_capacity = 'EV' then 'electric'
            when fuel in ('HYBRID', 'PLUG-IN HYBRID', 'PLUG-IN-HYBRID', 'PETROL/ELECTRIC') then 'hybrid'
            when fuel in ('GASOLINE', 'PETROL') then 'petrol'
            when fuel in ('DIESEL', 'DEISEL', 'DI ESEL', 'DIESE L') then 'diesel'
            else 'other'
        end as fuel_group,
        (body_type like '%AMBULANCE%' or body_type like '%HEARSE%'
            or upper(model) like '%AMBULANCE%' or upper(model) like '%HEARSE%') as is_ambulance_hearse
    from {{ ref('stg_kra_crsp_vehicles') }}
    where crsp_kes is not null
),
coded as (
    select
        *,
        case when is_ambulance_hearse then 'IMPORT_DUTY_AMBULANCE_HEARSE' else 'IMPORT_DUTY' end as import_duty_code,
        case
            when fuel_group = 'electric' then 'EXCISE_ELECTRIC'
            when fuel_group = 'hybrid' then 'EXCISE_HYBRID'
            when fuel_group = 'petrol' and engine_cc > 3000 then 'EXCISE_PETROL_OVER_3000'
            when fuel_group = 'petrol' and engine_cc > 1500 then 'EXCISE_PETROL_1500_3000'
            when fuel_group = 'petrol' and engine_cc > 1000 then 'EXCISE_PETROL_1000_1500'
            when fuel_group = 'diesel' and engine_cc > 2500 then 'EXCISE_DIESEL_OVER_2500'
            when fuel_group = 'diesel' and engine_cc > 1500 then 'EXCISE_DIESEL_1500_2500'
            when fuel_group = 'diesel' and engine_cc > 0 then 'EXCISE_DIESEL_UP_TO_1500'
            else null
        end as excise_code,
        case
            when fuel_group in ('electric', 'hybrid') then 'standard'
            when fuel_group in ('petrol', 'diesel') and engine_cc is not null then 'standard'
            else 'excise_assumed_zero'   -- unknown engine size / fuel (trucks, CNG, etc.)
        end as duty_calc_confidence
    from v
)
select
    c.*,
    ti.rate as import_duty_rate,
    coalesce(te.rate, 0.0) as excise_rate,
    tv.rate as vat_rate,
    tr.rate as rdl_rate,
    tf.rate as idf_rate,
    (ti.verified_flag and coalesce(te.verified_flag, true) and tv.verified_flag
        and tr.verified_flag and tf.verified_flag) as tax_rates_verified
from coded c
left join {{ ref('int_tax_rates_current') }} ti on ti.tax_code = c.import_duty_code
left join {{ ref('int_tax_rates_current') }} te on te.tax_code = c.excise_code
cross join (select * from {{ ref('int_tax_rates_current') }} where tax_code = 'VAT') tv
cross join (select * from {{ ref('int_tax_rates_current') }} where tax_code = 'RDL') tr
cross join (select * from {{ ref('int_tax_rates_current') }} where tax_code = 'IDF') tf
