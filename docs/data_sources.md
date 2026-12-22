# Data Sources

> - **KRA, CBK and KNBS reuse/redistribution terms must be verified before any redistribution** of the files in `data/raw/`. All licences below marked UNCONFIRMED are unverified.

| Source | File / Table | URL | Date Accessed | Licence / Terms | File Version | Status / Notes |
|---|---|---|---|---|---|---|
| KRA CRSP Matrix | `data/raw/kra/New-CRSP---July-2025.xlsx` | https://www.kra.go.ke/images/publications/New-CRSP---July-2025.xlsx | TBD | UNCONFIRMED — verify KRA reuse terms | July 2025 | Subject to legal/iCMS verification |
| KRA Valuation Template | `data/raw/kra/` (`NEW-Motor-Vehicle-Valuation-Template--Effective--1st-July-2023-final.xls`) | TBD | TBD | UNCONFIRMED — verify KRA reuse terms | Effective 1 July 2023 | Used for the worked-example logic; verify against official schedules |
| CBK Daily Exchange Rates | `data/raw/cbk/` (`daily-kes-exchange-rates-2026-12-22.csv`) | TBD | 2026-12-22 (per filename; confirm) | UNCONFIRMED — verify CBK reuse terms | 2024–2026; USD & JPY (per 100) | Verify JPY quoting basis (per 100) |
| KNBS Kenya Facts and Figures 2026 — Table 47 | `data/raw/knbs/kenya_vehicle_registrations_2021_2025.csv` | TBD | TBD | UNCONFIRMED — verify KNBS portal terms | 2021–2025 | 2025 provisional* |
| KNBS Table 19(c) Monthly Registrations | `data/raw/knbs/kenya_vehicle_registrations_jul2025_jun2026.csv` | TBD | TBD | UNCONFIRMED — verify KNBS portal terms | Jul 2025–Jun 2026 | 2026 provisional* |
| Assumptions CSVs | `data/raw/assumptions/` | N/A (internal) | N/A | N/A — internal assumptions, labelled `is_assumed=true` | — | Exporter prices, shipping, clearing fees, destination-country duties |
| Simulated Yard Data | `data/simulated/` | N/A (generated) | N/A | N/A — synthetic, labelled `is_simulated=true` | — | Acquisitions, sales, payments, arrears, days-to-sale |
