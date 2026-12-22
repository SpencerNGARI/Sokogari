# Row-level security (RLS)

Power BI enforces RLS inside the semantic model, so the same report shows each user only their rows. Open-source
Metabase does not offer this: per-user row restriction ("data sandboxing") is a paid-tier feature, so the Metabase
build relies on separate dashboards or database-level controls instead.

Roles filter the two small conformed dimensions, `dim_route` and `dim_payment_mode`
(see [model_design.md](model_design.md)). Because every relationship is single-direction dimension -> fact, a filter on a
dimension flows to `fct_yard_unit_economics`, `fct_customer_receivables` and `mart_route_payment_summary` automatically.
The measures in [measures.dax](measures.dax) need no changes.

## Roles (Desktop: Modeling -> Manage roles)

### 1. `Yard_Owner` — everything
| Table | DAX filter expression |
|---|---|
| `dim_route` | `TRUE()` |

Sees all four routes and all payment modes, including unsold stock.

### 2. `Imports_Manager` — imported stock only
| Table | DAX filter expression |
|---|---|
| `dim_route` | `[route_code] IN { "direct_import", "jp_auction" }` |

Sees imported units, their receivables, and the import rows of the route summary; all payment modes for those units.
Local trade-ins and consignment stock are hidden.

### 3. `Collections_Officer` — financed sales only
| Table | DAX filter expression |
|---|---|
| `dim_payment_mode` | `[payment_mode] IN { "hire_purchase", "bank_sacco_finance", "layby" }` |

Sees receivables and unit economics only for financed sales, across all routes. Unsold stock has a blank
payment mode, so it is hidden along with cash, trade-in top-up and order-on-demand sales.

## Test before publishing
1. Desktop: **Modeling -> View as** -> tick one role (optionally with a test user) -> OK.
2. Check, with the role active:
   - `Imports_Manager`: a `dim_route` slicer lists only `direct_import` and `jp_auction`; `Total Units Sold` is lower than for `Yard_Owner`.
   - `Collections_Officer`: `dim_payment_mode` lists only the three financed modes; `Units In Stock` is 0 (unsold stock has no payment mode).
   - `Yard_Owner`: totals equal the unfiltered model.
3. Publish, then in the service: dataset **Security** -> add users or groups to each role.

## Behaviour to know
- RLS applies to workspace **Viewers** (and app users). Members, Contributors and Admins can edit the dataset and bypass it.
- A user in **more than one role** gets the union of what each role allows.
- Filters on `dim_route` and `dim_payment_mode` hold under every visual because relationships are single-direction; do not
  switch any relationship to bi-directional without re-testing, as that can widen what a role can see.
- Optional dynamic RLS: add a `user_access` table (`email`, `route_code`) related to `dim_route` and use
  `[email] = USERPRINCIPALNAME()` in one role instead of fixed lists.
- Data is simulated and tax inputs are unverified; RLS here demonstrates the capability, not a production access policy.
