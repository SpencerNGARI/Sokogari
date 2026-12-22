-- KRA 2017 Toyota Auris worked example. Returns rows (= test failure) if outside 0.05 KSh.
with auris as (
    select
        2355704.00 as crsp_kes, 0.25 as dealer_margin_pct, 0.40 as depreciation_pct,
        0.25 as import_duty_rate, 0.25 as excise_rate, 0.16 as vat_rate,
        0.02 as rdl_rate, 0.035 as idf_rate
),
calc as (
    select * from {{ calc_kra_duties('auris', 'crsp_kes', 'dealer_margin_pct', 'depreciation_pct',
                                     'import_duty_rate', 'excise_rate', 'vat_rate', 'rdl_rate', 'idf_rate') }}
)
select *
from calc
where not (abs(customs_value_cif - 623855.40) <= 0.05
       and abs(total_duties_kes - 541194.56) <= 0.05)
