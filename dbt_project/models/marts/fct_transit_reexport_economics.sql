-- One row per simulated cross-border deal. Compares flow (a) transit_sct_rects with flow (b)
-- cleared_reexport_assumed on net margin, time to destination and FX exposure.
-- UNVERIFIED: destination duties come from seed_destination_assumptions (assumed), the transit/SCT mechanics and
-- the re-export duty drawback are assumptions. Nothing in this model is a KRA- or destination-verified rule.
select
    t.deal_id,
    t.vehicle_id,
    t.flow_type,
    t.dest_country,
    d.country_name as dest_country_name,
    d.corridor_regime,
    d.rects_required,
    t.rects_seal_id,
    t.order_date,
    t.sale_date,
    t.mombasa_dwell_days,
    t.transit_days,
    t.mombasa_dwell_days + t.transit_days as days_release_to_destination,
    date_diff('day', t.order_date, t.sale_date) as days_order_to_sale,
    t.customs_value_cif_kes,
    t.purchase_cost_kes,
    t.port_clearing_kes + t.rects_transit_fees_kes + t.border_fee_kes + t.haulage_kes as logistics_and_fees_kes,
    t.kenya_duties_kes,
    t.assumed_duty_drawback_kes,
    t.sale_price_kes,
    t.net_margin_kes,
    t.net_margin_kes / nullif(t.sale_price_kes, 0) as net_margin_pct,
    -- FX: exposure = foreign-currency invoice + USD sale, valued at the order-date rates
    t.invoice_ccy,
    t.invoice_amount * t.fx_order_rate as fx_purchase_exposure_kes,
    t.sale_price_usd * t.fx_usd_order_rate as fx_sale_exposure_kes,
    t.fx_gain_loss_kes,
    -- destination duty: ASSUMED, informational, borne by the destination buyer
    d.assumed_dest_duty_pct,
    t.customs_value_cif_kes * d.assumed_dest_duty_pct as assumed_dest_duty_kes,
    t.sale_price_kes + t.customs_value_cif_kes * d.assumed_dest_duty_pct as buyer_all_in_price_kes,
    -- drawback % of Kenyan duties needed for net margin >= 0 (flow b only)
    case when t.flow_type = 'cleared_reexport_assumed' and t.kenya_duties_kes > 0
         then greatest(0.0, (t.kenya_duties_kes - (t.net_margin_kes + t.kenya_duties_kes - t.assumed_duty_drawback_kes))
                       / t.kenya_duties_kes) end as breakeven_drawback_pct,
    -- assumption / verification flags
    t.is_assumed as flow_is_assumed,
    t.rule_verified,
    d.is_assumed as dest_duty_is_assumed,
    d.verified_flag as dest_duty_verified,
    (t.flow_type = 'cleared_reexport_assumed') as reexport_tax_rule_unverified,
    (not t.rule_verified or not d.verified_flag) as has_unverified_rules,
    t.is_simulated
from {{ ref('stg_sim_transit_deals') }} t
join {{ ref('seed_destination_assumptions') }} d on d.country_code = t.dest_country
