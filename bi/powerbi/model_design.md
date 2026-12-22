# Power BI semantic model — Sokogari

Source: PostgreSQL database **`sokogari_bi`** (loaded by `src/export/sync_duckdb_to_postgres.py`), **Import** mode.
dbt remains the single source of truth: the model only relates and aggregates finished dbt columns. It does not
recalculate duties, landed cost or margin (`landed_cost_kes`, `gross_margin_kes`, `arrears_kes`, … come from dbt).
All yard data is simulated (`is_simulated = true`).

## 1. Tables

| Model table | Source | Grain | Key |
|---|---|---|---|
| `dim_vehicle` | `staging.stg_kra_crsp_vehicles` | one CRSP vehicle profile | `vehicle_id` |
| `dim_date` | DAX calculated table (below) | one day | `Date` |
| `dim_route` | DAX calculated table (below) | one acquisition route | `route_code` |
| `dim_payment_mode` | DAX calculated table (below) | one payment mode | `payment_mode` |
| `fct_yard_unit_economics` | `marts.fct_yard_unit_economics` | one acquisition (`acq_id`) | `acq_id` |
| `fct_customer_receivables` | `marts.fct_customer_receivables` | one sale (`sale_id`) | `sale_id` |
| `mart_route_payment_summary` | `marts.mart_route_payment_summary` | one (route, payment mode) | composite |

Optional: `stg_cbk_fx_rates` (`staging`) for FX trend visuals, related many-to-one to `dim_date` on `rate_date`
(single direction). `fct_landed_cost_reference` is not part of this model (use it for what-if pages only).

`dim_route` and `dim_payment_mode` are small conformed dimensions derived from the data, so row-level security
(see [rls_roles.md](rls_roles.md)) filters one table and propagates to all three facts.

## 2. Star schema

```
   +--------------+                                         +--------------------+
   |  dim_vehicle |  1                                   1  |      dim_date      |
   | (stg_kra_    +---------+                   +-----------+  PK Date           |
   |  crsp_       |         |                   |           +--------------------+
   |  vehicles)   |         | *                 | *   (sale_date active;
   +--------------+   +-----+-------------+     |      order_date, arrival_date inactive)
   PK vehicle_id      | fct_yard_unit_    +-----+
                      | economics         |  *       1   +--------------+
                      | PK acq_id         +--------------+  dim_route   +----+
                      | FK vehicle_id     |  (acq_mode)  | PK route_code|    |
                      | FK sale_date ...  |              +------+-------+    | 1
                      | FK acq_mode       |                     | 1          |
                      | FK payment_mode   |  *       1   +------+---------+  |
                      |                   +------------->+ dim_payment_   |  |
                      +-------------------+              | mode           |  |
                                                         | PK payment_mode|  |
   +--------------+                                      +---+--------+---+  |
   |  dim_vehicle |  1       *   +-------------------+  *    | 1      | 1    |
   |   (same)     +--------------+ fct_customer_     +-------+        |      |
   +--------------+              | receivables       |  (payment_mode)|      |
                                 | PK sale_id        +----------------+------+
   +--------------+  1       *   | FK vehicle_id     |  *  (acq_mode)  to dim_route
   |  dim_date    +--------------+ FK sale_date      |
   |   (same)     |              | FK acq_mode       |
   +--------------+              | FK payment_mode   |
                                 +-------------------+

   dim_route  1 ---- * mart_route_payment_summary * ---- 1 dim_payment_mode
                       (acq_mode, payment_mode)  [pre-aggregated; matrix visual only]
```

Filter direction everywhere: **dimension -> fact** (single). `*` = many side, `1` = one side.

`dim_route` and `dim_payment_mode` each connect to **all three** fact/mart tables; `dim_vehicle` and `dim_date`
connect to the two fact tables. There is deliberately **no direct relationship** between the two fact tables:
they are compared through the shared dimensions, which avoids ambiguous filter paths.

## 3. Relationships

| # | From (many side) | To (one side) | Cardinality | Cross-filter | Active |
|---|---|---|---|---|---|
| 1 | `fct_yard_unit_economics[vehicle_id]` | `dim_vehicle[vehicle_id]` | many-to-one | Single (dim -> fact) | yes |
| 2 | `fct_customer_receivables[vehicle_id]` | `dim_vehicle[vehicle_id]` | many-to-one | Single | yes |
| 3 | `fct_yard_unit_economics[sale_date]` | `dim_date[Date]` | many-to-one | Single | **yes** |
| 4 | `fct_yard_unit_economics[order_date]` | `dim_date[Date]` | many-to-one | Single | no (`USERELATIONSHIP`) |
| 5 | `fct_yard_unit_economics[arrival_date]` | `dim_date[Date]` | many-to-one | Single | no (`USERELATIONSHIP`) |
| 6 | `fct_customer_receivables[sale_date]` | `dim_date[Date]` | many-to-one | Single | yes |
| 7 | `fct_yard_unit_economics[acq_mode]` | `dim_route[route_code]` | many-to-one | Single | yes |
| 8 | `fct_customer_receivables[acq_mode]` | `dim_route[route_code]` | many-to-one | Single | yes |
| 9 | `mart_route_payment_summary[acq_mode]` | `dim_route[route_code]` | many-to-one | Single | yes |
| 10 | `fct_yard_unit_economics[payment_mode]` | `dim_payment_mode[payment_mode]` | many-to-one | Single | yes |
| 11 | `fct_customer_receivables[payment_mode]` | `dim_payment_mode[payment_mode]` | many-to-one | Single | yes |
| 12 | `mart_route_payment_summary[payment_mode]` | `dim_payment_mode[payment_mode]` | many-to-one | Single | yes |

Rules:
- **All relationships are single-direction, dimension -> fact.** No bi-directional filtering (it would create ambiguity and
  weaken RLS). Unsold units have a blank `sale_date` and `payment_mode`, so they sit under the blank member of those
  dimensions; this is intentional (stock measures remove the date filter, see `measures.dax`).
- `mart_route_payment_summary` is **pre-aggregated**: use it for the route x payment-mode matrix and its columns only
  (not for additive measures); everything else is measured from the two fact tables.
- Mark `dim_date` as the model's date table (`Date` column).
- Hide key and foreign-key columns, flag columns used only by measures (`is_sold`, `is_over_*`), and `is_simulated`.

## 4. Calculated tables

```dax
dim_date =
VAR _cal = CALENDAR ( DATE ( 2024, 1, 1 ), DATE ( 2027, 12, 31 ) )
RETURN
    ADDCOLUMNS (
        _cal,
        "Year", YEAR ( [Date] ),
        "Quarter", "Q" & QUARTER ( [Date] ),
        "Month Number", MONTH ( [Date] ),
        "Month", FORMAT ( [Date], "mmm yyyy" ),
        "Month Start", DATE ( YEAR ( [Date] ), MONTH ( [Date] ), 1 )
    )

dim_route =
DISTINCT (
    SELECTCOLUMNS ( fct_yard_unit_economics, "route_code", fct_yard_unit_economics[acq_mode] )
)

dim_payment_mode =
DISTINCT (
    SELECTCOLUMNS ( fct_customer_receivables, "payment_mode", fct_customer_receivables[payment_mode] )
)

LGD =   -- what-if table used by [LGD Assumption]
SELECTCOLUMNS ( GENERATESERIES ( 0, 1, 0.05 ), "LGD", [Value] )
```
Sort `dim_date[Month]` by `dim_date[Month Start]`.

## 5. Load notes
- Connector: *PostgreSQL database* -> server `localhost:5432` (or your host), database `sokogari_bi`, Import.
  Use the same credentials as `.env` (`POSTGRES_USER` / `POSTGRES_PASSWORD`).
- Refresh: re-run `dbt run` then the sync script, then refresh the dataset. In the Power BI service a local Postgres needs
  an on-premises data gateway.
- Boolean dbt flags arrive as True/False; keep them as True/False (the measures compare with `TRUE()` / `FALSE()`).
- Provisional values: tax rates and fees behind `landed_cost_kes` are unverified/assumed. Add that as a report footnote.
