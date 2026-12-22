-- Corridor summary by (dest_country, flow_type). SIMULATED data; all destination duties and the
-- re-export rule are unverified assumptions (flags carried through).
select
    dest_country,
    flow_type,
    count(*) as deals,
    avg(net_margin_kes) as avg_net_margin_kes,
    avg(net_margin_pct) as avg_net_margin_pct,
    avg(days_release_to_destination) as avg_days_release_to_destination,
    avg(days_order_to_sale) as avg_days_order_to_sale,
    avg(fx_purchase_exposure_kes + fx_sale_exposure_kes) as avg_fx_exposure_kes,
    avg(fx_gain_loss_kes) as avg_fx_gain_loss_kes,
    avg(kenya_duties_kes) as avg_kenya_duties_kes,
    avg(assumed_dest_duty_kes) as avg_assumed_dest_duty_kes,
    avg(breakeven_drawback_pct) as avg_breakeven_drawback_pct,
    bool_or(reexport_tax_rule_unverified) as reexport_tax_rule_unverified,
    bool_or(has_unverified_rules) as has_unverified_rules
from {{ ref('fct_transit_reexport_economics') }}
group by 1, 2
