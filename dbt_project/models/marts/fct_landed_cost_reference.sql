-- Indicative landed cost by vehicle x age (years) x acquisition route.
-- Imported routes: customs value derived from CRSP (KRA formula) + duties + fees.
-- Local routes: depreciated CRSP (previously-registered schedule), no duties.
-- All rates / fees come from seeds; fees are ASSUMED placeholders. Indicative only.
with ages as (
    select * from (values (3), (5), (7)) t(age_years)
),
priced as (
    select
        p.*,
        a.age_years,
        d.depreciation_pct,
        {{ var('crsp_dealer_margin_pct') }} as dealer_margin_pct,
        dl.depreciation_pct as local_depreciation_pct
    from {{ ref('int_vehicle_tax_profile') }} p
    cross join ages a
    left join {{ ref('seed_crsp_depreciation_direct') }} d
        on a.age_years * 12 > d.age_from_months and a.age_years * 12 <= d.age_to_months
    left join {{ ref('seed_crsp_depreciation_local') }} dl
        on dl.age_years = a.age_years
),
duties as (
    select * from {{ calc_kra_duties('priced', 'crsp_kes', 'dealer_margin_pct', 'depreciation_pct',
        'import_duty_rate', 'excise_rate', 'vat_rate', 'rdl_rate', 'idf_rate') }}
),
route_fees as (
    select rf.route_code, sum(f.fee_kes) as clearing_fees_kes
    from {{ ref('seed_route_fee_stages') }} rf
    join {{ ref('seed_clearing_fees') }} f on f.fee_stage = rf.fee_stage
    group by 1
)
select
    d.vehicle_id,
    d.make, d.model, d.model_number, d.body_type, d.fuel, d.fuel_group,
    d.engine_cc, d.battery_kwh, d.crsp_kes,
    d.age_years,
    r.route_code,
    r.is_imported,
    r.base_value_basis,
    case when r.is_imported then d.depreciation_pct else d.local_depreciation_pct end as depreciation_pct,
    case when r.is_imported then d.customs_value_cif else d.crsp_kes * (1 - d.local_depreciation_pct) end as base_value_kes,
    case when r.is_imported then d.import_duty_kes else 0 end as import_duty_kes,
    case when r.is_imported then d.excise_duty_kes else 0 end as excise_duty_kes,
    case when r.is_imported then d.vat_kes else 0 end as vat_kes,
    case when r.is_imported then d.rdl_kes else 0 end as rdl_kes,
    case when r.is_imported then d.idf_kes else 0 end as idf_kes,
    case when r.is_imported then d.total_duties_kes else 0 end as total_duties_kes,
    coalesce(rf.clearing_fees_kes, 0) as clearing_fees_kes,
    (case when r.is_imported then d.customs_value_cif else d.crsp_kes * (1 - d.local_depreciation_pct) end)
        + (case when r.is_imported then d.total_duties_kes else 0 end)
        + coalesce(rf.clearing_fees_kes, 0) as landed_cost_kes,
    d.duty_calc_confidence,
    d.tax_rates_verified,
    true as fees_are_assumed,
    true as is_indicative,
    (select max(as_of_date) from {{ ref('int_tax_rates_current') }}) as as_of_date
from duties d
cross join {{ ref('seed_acquisition_routes') }} r
left join route_fees rf on rf.route_code = r.route_code
