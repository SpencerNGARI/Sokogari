# Metabase dashboard specification

Connection: database **sokogari_bi** (PostgreSQL). Every query reads dbt-built tables in `marts.*` / `staging.*`;
Metabase only filters, groups and sums them. **No tax, duty or margin formulas are defined in Metabase** — use
`gross_margin_kes`, `gross_margin_pct`, `landed_cost_kes`, `fx_gain_loss_kes`, `arrears_kes`, etc. as delivered by dbt.
(`sum(gross_margin_kes) / sum(sale_price_kes)` is an aggregation of dbt columns, used for portfolio-level margin %.)

All data is **simulated** (`is_simulated = true`); put that in each dashboard's description. Amounts are KES.
Optional filters use Metabase's `[[ ... {{var}} ]]` syntax; "Field filter" = map the variable to the column with a Field Filter widget.
Vehicle slicers come from `staging.stg_kra_crsp_vehicles` (`v`) joined on `vehicle_id`.

Dashboard-level filters (wire to every card that has the variable): **Sale date** (date range, `sale_date`),
**Sourcing route** (`acq_mode`), **Make**, **Fuel**.

---

## 1. Owner Executive Summary

| # | Card | Chart | Metric |
|---|---|---|---|
| 1.1 | Units sold | Number | count of sold units |
| 1.2 | Revenue | Number (KES, compact) | sum sale price |
| 1.3 | Gross margin | Number + secondary % | sum gross margin KES, weighted margin % |
| 1.4 | Stock on hand | Number | unsold, arrived units |
| 1.5 | Arrears / default rate | Number (two) | arrears KES; 90+ DPD share of sales |
| 1.6 | Monthly sales & margin | Combo: bars = revenue, line = margin % | by sale month |
| 1.7 | Margin % by route | Horizontal bar | weighted margin % per `acq_mode` |

```sql
-- 1.1 Units sold
SELECT count(*) AS units_sold
FROM marts.fct_yard_unit_economics u
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]]
  [[AND u.sale_date >= {{from_date}}]] [[AND u.sale_date <= {{to_date}}]];

-- 1.2 Revenue
SELECT sum(u.sale_price_kes) AS revenue_kes
FROM marts.fct_yard_unit_economics u
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]]
  [[AND u.sale_date >= {{from_date}}]] [[AND u.sale_date <= {{to_date}}]];

-- 1.3 Gross margin (KES and weighted %)
SELECT sum(u.gross_margin_kes) AS gross_margin_kes,
       sum(u.gross_margin_kes) / NULLIF(sum(u.sale_price_kes), 0) AS gross_margin_pct
FROM marts.fct_yard_unit_economics u
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]]
  [[AND u.sale_date >= {{from_date}}]] [[AND u.sale_date <= {{to_date}}]];

-- 1.4 Stock on hand (arrived, unsold) and value at landed cost
SELECT count(*) AS units_in_stock, sum(u.landed_cost_kes) AS stock_value_kes
FROM marts.fct_yard_unit_economics u
WHERE NOT u.is_sold AND u.days_in_stock IS NOT NULL
  [[AND u.acq_mode = {{acq_mode}}]];

-- 1.5 Receivables headline
SELECT sum(r.arrears_kes) AS arrears_kes,
       avg(r.is_default_90plus::int) AS default_rate
FROM marts.fct_customer_receivables r
WHERE true [[AND r.sale_date >= {{from_date}}]] [[AND r.sale_date <= {{to_date}}]];

-- 1.6 Monthly sales & margin
SELECT date_trunc('month', u.sale_date)::date AS sale_month,
       sum(u.sale_price_kes) AS revenue_kes,
       sum(u.gross_margin_kes) / NULLIF(sum(u.sale_price_kes), 0) AS gross_margin_pct
FROM marts.fct_yard_unit_economics u
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]]
  [[AND u.sale_date >= {{from_date}}]] [[AND u.sale_date <= {{to_date}}]]
GROUP BY 1 ORDER BY 1;

-- 1.7 Margin % by route
SELECT u.acq_mode,
       sum(u.gross_margin_kes) / NULLIF(sum(u.sale_price_kes), 0) AS gross_margin_pct
FROM marts.fct_yard_unit_economics u
WHERE u.is_sold
  [[AND u.sale_date >= {{from_date}}]] [[AND u.sale_date <= {{to_date}}]]
GROUP BY 1 ORDER BY 2 DESC;
```

---

## 2. Ageing Stock & Inventory Turn

Ageing flags (`is_over_60_days`, `is_over_90_days`) and `days_in_stock` come from dbt (as of `sim_as_of_date`).

| # | Card | Chart | Metric |
|---|---|---|---|
| 2.1 | Unsold units >60 / >90 days | Number (two) | counts by flag |
| 2.2 | Average days to sale | Number | avg `days_to_sale` (sold) |
| 2.3 | Inventory turn (annualised) | Number | 365 / avg days to sale |
| 2.4 | Stock ageing buckets | Stacked bar (x = bucket, series = route) | unit count and value |
| 2.5 | Avg days to sale by month | Line | by sale month, series = route |
| 2.6 | Aged stock list (>90 days) | Table, sort days desc | make, model, route, days, landed cost |

Filters: Sourcing route, Make, Fuel.

```sql
-- 2.1 Over 60 / 90 days (unsold)
SELECT count(*) FILTER (WHERE u.is_over_60_days) AS over_60_days,
       count(*) FILTER (WHERE u.is_over_90_days) AS over_90_days
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE NOT u.is_sold AND u.days_in_stock IS NOT NULL
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]];

-- 2.2 Average days to sale
SELECT avg(u.days_to_sale) AS avg_days_to_sale
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]];

-- 2.3 Inventory turn (annualised)
SELECT 365.0 / NULLIF(avg(u.days_to_sale), 0) AS inventory_turn
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]];

-- 2.4 Ageing buckets (unsold)
SELECT CASE WHEN u.days_in_stock <= 30 THEN '0-30'
            WHEN u.days_in_stock <= 60 THEN '31-60'
            WHEN u.days_in_stock <= 90 THEN '61-90'
            ELSE '90+' END AS ageing_bucket,
       u.acq_mode,
       count(*) AS units,
       sum(u.landed_cost_kes) AS landed_cost_kes
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE NOT u.is_sold AND u.days_in_stock IS NOT NULL
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]]
GROUP BY 1, 2 ORDER BY 1, 2;

-- 2.5 Avg days to sale by month
SELECT date_trunc('month', u.sale_date)::date AS sale_month, u.acq_mode,
       avg(u.days_to_sale) AS avg_days_to_sale
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]]
GROUP BY 1, 2 ORDER BY 1, 2;

-- 2.6 Aged stock list
SELECT u.acq_id, v.make, v.model, v.fuel, u.acq_mode, u.mfg_year,
       u.days_in_stock, u.landed_cost_kes, u.logbook_status
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE NOT u.is_sold AND u.is_over_90_days
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]]
ORDER BY u.days_in_stock DESC;
```

---

## 3. Margin by Sourcing Route & Vehicle

| # | Card | Chart | Metric |
|---|---|---|---|
| 3.1 | Margin % by route | Bar | weighted margin %, units as tooltip |
| 3.2 | Route x payment mode | Pivot table / heatmap (rows = route, cols = payment mode, cell colour = margin %) | `avg_gross_margin_pct` from `mart_route_payment_summary` |
| 3.3 | Top 15 models by gross margin | Horizontal bar | sum gross margin KES per make + model |
| 3.4 | Landed cost vs margin | Scatter (x = landed cost, y = margin %, colour = route) | one point per sold unit |
| 3.5 | Reference landed cost by route | Grouped bar (x = age years, series = route) | avg `landed_cost_kes` from `fct_landed_cost_reference` |
| 3.6 | Duty share of reference landed cost | Stacked bar by route | avg duties vs avg base value + fees |

Filters: Sourcing route, Make, Fuel, Vehicle age (years).

```sql
-- 3.1 Margin % by route
SELECT u.acq_mode,
       sum(u.gross_margin_kes) / NULLIF(sum(u.sale_price_kes), 0) AS gross_margin_pct,
       count(*) AS units
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE u.is_sold
  [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]]
  [[AND u.sale_date >= {{from_date}}]] [[AND u.sale_date <= {{to_date}}]]
GROUP BY 1 ORDER BY 2 DESC;

-- 3.2 Route x payment mode
SELECT acq_mode, payment_mode, unit_count, avg_gross_margin_pct,
       avg_landed_cost_kes, avg_days_to_sale, default_rate
FROM marts.mart_route_payment_summary
WHERE true [[AND acq_mode = {{acq_mode}}]]
ORDER BY acq_mode, payment_mode;

-- 3.3 Top 15 models by gross margin
SELECT v.make || ' ' || v.model AS vehicle, sum(u.gross_margin_kes) AS gross_margin_kes, count(*) AS units
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]]
GROUP BY 1 ORDER BY 2 DESC LIMIT 15;

-- 3.4 Landed cost vs margin (scatter)
SELECT u.acq_id, u.acq_mode, u.landed_cost_kes, u.gross_margin_pct
FROM marts.fct_yard_unit_economics u
JOIN staging.stg_kra_crsp_vehicles v USING (vehicle_id)
WHERE u.is_sold
  [[AND u.acq_mode = {{acq_mode}}]] [[AND v.make = {{make}}]] [[AND v.fuel = {{fuel}}]];

-- 3.5 Reference landed cost by route and age
SELECT r.age_years, r.route_code, avg(r.landed_cost_kes) AS avg_landed_cost_kes
FROM marts.fct_landed_cost_reference r
WHERE true
  [[AND r.route_code = {{acq_mode}}]] [[AND r.make = {{make}}]] [[AND r.fuel_group = {{fuel_group}}]]
  [[AND r.age_years = {{age_years}}]]
GROUP BY 1, 2 ORDER BY 1, 2;

-- 3.6 Duty vs base value + fees (reference)
SELECT r.route_code,
       avg(r.base_value_kes) AS avg_base_value_kes,
       avg(r.total_duties_kes) AS avg_duties_kes,
       avg(r.clearing_fees_kes) AS avg_fees_kes
FROM marts.fct_landed_cost_reference r
WHERE true
  [[AND r.make = {{make}}]] [[AND r.fuel_group = {{fuel_group}}]] [[AND r.age_years = {{age_years}}]]
GROUP BY 1 ORDER BY 1;
```

> `fct_landed_cost_reference` is an indicative reference: fees are assumed placeholders and tax rates are unverified (see `tax_rates_verified`, `fees_are_assumed`). Add that note to the dashboard description.

---

## 4. Receivables / Arrears & Collections

| # | Card | Chart | Metric |
|---|---|---|---|
| 4.1 | Total due / collected / arrears | Number x3 | sums |
| 4.2 | Collection rate | Gauge (0–100%) | collected / due |
| 4.3 | Arrears & default rate by payment mode | Combo: bars = arrears KES, line = default rate | `fct_receivables_by_payment_mode` |
| 4.4 | Days-past-due distribution | Bar | sales by max DPD bucket |
| 4.5 | Arrears by sale month | Line | cohort view |
| 4.6 | Top 20 accounts in arrears | Table | sale, mode, due, collected, arrears, max DPD |

Filters: Payment mode, Sale date. (`is_default_90plus` = max DPD >= 90, defined in dbt.)

```sql
-- 4.1 / 4.2 Totals and collection rate
SELECT sum(r.total_due_kes) AS total_due_kes,
       sum(r.total_collected_kes) AS total_collected_kes,
       sum(r.arrears_kes) AS arrears_kes,
       100.0 * sum(r.total_collected_kes) / NULLIF(sum(r.total_due_kes), 0) AS collection_rate_pct
FROM marts.fct_customer_receivables r
WHERE true
  [[AND r.payment_mode = {{payment_mode}}]]
  [[AND r.sale_date >= {{from_date}}]] [[AND r.sale_date <= {{to_date}}]];

-- 4.3 By payment mode (dbt roll-up table)
SELECT payment_mode, arrears_kes, default_rate, collection_rate_pct, sales_count
FROM marts.fct_receivables_by_payment_mode
WHERE payment_mode <> 'cash_full'
  [[AND payment_mode = {{payment_mode}}]]
ORDER BY arrears_kes DESC;

-- 4.4 Days-past-due distribution
SELECT CASE WHEN r.max_dpd = 0 THEN '0'
            WHEN r.max_dpd <= 30 THEN '1-30'
            WHEN r.max_dpd <= 60 THEN '31-60'
            WHEN r.max_dpd < 90 THEN '61-89'
            ELSE '90+' END AS dpd_bucket,
       count(*) AS sales
FROM marts.fct_customer_receivables r
WHERE r.instalments_due > 0
  [[AND r.payment_mode = {{payment_mode}}]]
  [[AND r.sale_date >= {{from_date}}]] [[AND r.sale_date <= {{to_date}}]]
GROUP BY 1 ORDER BY min(r.max_dpd);

-- 4.5 Arrears by sale month
SELECT date_trunc('month', r.sale_date)::date AS sale_month,
       sum(r.arrears_kes) AS arrears_kes,
       sum(r.total_due_kes) AS total_due_kes
FROM marts.fct_customer_receivables r
WHERE r.instalments_due > 0
  [[AND r.payment_mode = {{payment_mode}}]]
GROUP BY 1 ORDER BY 1;

-- 4.6 Top 20 accounts in arrears
SELECT r.sale_id, r.payment_mode, r.sale_date, r.total_due_kes, r.total_collected_kes,
       r.arrears_kes, r.max_dpd, r.instalments_missed, r.is_default_90plus
FROM marts.fct_customer_receivables r
WHERE r.arrears_kes > 0
  [[AND r.payment_mode = {{payment_mode}}]]
ORDER BY r.arrears_kes DESC LIMIT 20;
```

---

## 5. FX Exposure

FX gain/loss is computed in dbt (`fx_gain_loss_kes` = invoice amount x (order rate − clearance rate); positive = gain).

| # | Card | Chart | Metric |
|---|---|---|---|
| 5.1 | CBK rate trend | Line (x = date, series = currency) | `kes_per_unit` for USD and JPY |
| 5.2 | Net FX gain/loss | Number | sum `fx_gain_loss_kes` (sold + unsold) |
| 5.3 | FX gain/loss by month & currency | Stacked bar, diverging colours | by arrival month |
| 5.4 | Foreign-currency purchases by currency | Donut | invoice amounts converted at order rate |
| 5.5 | Open exposure: units in transit | Table | invoice amount, currency, order rate, latest CBK rate |
| 5.6 | Avg FX gain/loss per unit by route | Bar | from `mart_route_payment_summary` |

Filters: Currency (`invoice_ccy`), Arrival date.

```sql
-- 5.1 CBK rate trend
SELECT f.rate_date, f.currency_code, f.kes_per_unit
FROM staging.stg_cbk_fx_rates f
WHERE f.is_target_currency
  [[AND f.currency_code = {{currency}}]]
  [[AND f.rate_date >= {{from_date}}]] [[AND f.rate_date <= {{to_date}}]]
ORDER BY 1, 2;

-- 5.2 Net FX gain/loss
SELECT sum(u.fx_gain_loss_kes) AS net_fx_gain_loss_kes
FROM marts.fct_yard_unit_economics u
WHERE u.invoice_ccy <> 'KES'
  [[AND u.invoice_ccy = {{currency}}]]
  [[AND u.arrival_date >= {{from_date}}]] [[AND u.arrival_date <= {{to_date}}]];

-- 5.3 FX gain/loss by arrival month and currency
SELECT date_trunc('month', u.arrival_date)::date AS arrival_month, u.invoice_ccy,
       sum(u.fx_gain_loss_kes) AS fx_gain_loss_kes
FROM marts.fct_yard_unit_economics u
WHERE u.invoice_ccy <> 'KES'
  [[AND u.invoice_ccy = {{currency}}]]
GROUP BY 1, 2 ORDER BY 1, 2;

-- 5.4 Purchases by currency (KES equivalent at order rate)
SELECT u.invoice_ccy,
       sum(u.invoice_amount * u.fx_order_rate) AS purchases_kes_at_order_rate,
       count(*) AS units
FROM marts.fct_yard_unit_economics u
WHERE true [[AND u.invoice_ccy = {{currency}}]]
GROUP BY 1 ORDER BY 2 DESC;

-- 5.5 Open exposure: ordered but not yet cleared
SELECT u.acq_id, u.acq_mode, u.invoice_ccy, u.invoice_amount, u.order_date, u.arrival_date,
       u.fx_order_rate,
       (SELECT f.kes_per_unit FROM staging.stg_cbk_fx_rates f
         WHERE f.currency_code = u.invoice_ccy
         ORDER BY f.rate_date DESC LIMIT 1) AS latest_cbk_rate
FROM marts.fct_yard_unit_economics u
WHERE u.fx_clearance_rate IS NULL AND u.invoice_ccy <> 'KES'
  [[AND u.invoice_ccy = {{currency}}]]
ORDER BY u.arrival_date;

-- 5.6 Avg FX gain/loss per unit by route
SELECT acq_mode, sum(avg_fx_gain_loss_kes * unit_count) / NULLIF(sum(unit_count), 0) AS avg_fx_gain_loss_kes
FROM marts.mart_route_payment_summary
WHERE acq_mode IN ('direct_import', 'jp_auction')
GROUP BY 1;
```
