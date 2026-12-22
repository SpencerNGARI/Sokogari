{#
  calc_kra_duties: KRA duty stack derived backwards from CRSP.

  Returns a subquery (wrap it in `from {{ calc_kra_duties(...) }}`) with every column of
  `relation` plus: customs_value_cif, import_duty_kes, excise_duty_kes, vat_kes,
  rdl_kes, idf_kes, total_duties_kes.  All other arguments are SQL expressions / column
  names evaluated against `relation`.

  KRA worked-example formula:
    CIF = CRSP / (1+margin) / (1+VAT) / (1+excise) / (1+import duty) * (1 - depreciation)
    import duty = CIF * duty rate
    excise      = (CIF + import duty) * excise rate
    VAT         = (CIF + import duty + excise) * VAT rate
    RDL / IDF   = CIF * rate
    total       = import duty + excise + VAT + RDL + IDF
#}
{% macro calc_kra_duties(relation, crsp_kes, dealer_margin_pct, depreciation_pct,
                         import_duty_rate, excise_rate, vat_rate, rdl_rate, idf_rate) -%}
(
    with _cif as (
        select r.*,
            ({{ crsp_kes }} / (1 + {{ dealer_margin_pct }}) / (1 + {{ vat_rate }})
                / (1 + {{ excise_rate }}) / (1 + {{ import_duty_rate }})
                * (1 - {{ depreciation_pct }})) as customs_value_cif
        from {{ relation }} r
    ),
    _duty as (
        select *, customs_value_cif * {{ import_duty_rate }} as import_duty_kes from _cif
    ),
    _excise as (
        select *, (customs_value_cif + import_duty_kes) * {{ excise_rate }} as excise_duty_kes from _duty
    ),
    _vat as (
        select *, (customs_value_cif + import_duty_kes + excise_duty_kes) * {{ vat_rate }} as vat_kes from _excise
    ),
    _levies as (
        select *,
            customs_value_cif * {{ rdl_rate }} as rdl_kes,
            customs_value_cif * {{ idf_rate }} as idf_kes
        from _vat
    )
    select *, import_duty_kes + excise_duty_kes + vat_kes + rdl_kes + idf_kes as total_duties_kes
    from _levies
)
{%- endmacro %}
