# Memo: where to put the next shilling

**To:** Managing Director, car yard (Mombasa-sourced stock) | **Basis:** calibrated **synthetic** yard records — see disclaimer

**Question.** Which sourcing route, vehicle type and payment mode give the best margin and cash return after import costs, holding time, FX and credit risk?

**Short answer.** On this simulation, route moves gross margin little (about 12% for imports and local trade-ins; consignment ~6%, being commission). The differences that matter are **time on the lot, FX and credit risk**. Local trade-ins sold for cash are fastest and have no FX; financing imports on hire purchase gives up most of the return; and cross-border sales should go under transit, not cleared re-export.

| Route + payment mode | Units | Gross margin | Avg days to sale | Default (90+ DPD) | Margin after expected default loss* | Annualised return on cost** |
|---|---|---|---|---|---|---|
| local_trade_in + cash_full | 52 | 11.4% | 36.2 | 0% | 11.4% | **1.30** |
| jp_auction + cash_full | 32 | 11.7% | 41.8 | 0% | 11.7% | 1.16 |
| direct_import + cash_full | 60 | 13.5% | 54.0 | 0% | 13.5% | 1.06 |
| local_trade_in + hire_purchase | 29 | 13.3% | 46.3 | 6.9% | 11.6% | 1.05 |
| direct_import + hire_purchase | 62 | 12.5% | 49.3 | **16.1%** | 7.5% | 0.63 |
| jp_auction + hire_purchase | 27 | 10.3% | 43.0 | 18.5% | 3.1% | 0.30 |

*60% loss-given-default (illustrative), on amount due. **Margin after loss ÷ landed cost ÷ (days to sale/365); ignores hire-purchase markup income and instalment collection time, so it flatters hire purchase on speed and understates its income. Groups under 20 units are omitted; differences between close rows are within noise.

**What the numbers say**
- **Speed:** `local_trade_in` sells in ~36 days when paid in cash, ~14–18 days faster than `direct_import` (49.8 days on average, 54.0 for cash) and with **zero FX exposure**.
- **Credit:** `direct_import` sold on hire purchase defaults at **16.1%** versus 0% for cash, for a similar ~12–13% gross margin. Across modes, hire purchase defaults 14.1%, layby 11.1%, bank/sacco finance 0.7%.
- **FX:** `jp_auction` carries the JPY drag: −KSh 4,122 per cleared JPY unit on average (−0.33% of invoice value; −KSh 577k across 140 units) versus −0.06% on USD invoices. Real but small next to credit risk.
- **Cross-border:** `transit_sct_rects` averages **+5.0% net margin** (79 deals, 19 loss-making, ~14 days to destination) versus **−11.7%** for `cleared_reexport_assumed` (41 deals, 36 loss-making, ~18 days) **assuming 70% of Kenyan duties are recoverable**. The break-even recovery rate averages ~94% by deal (corridors 74%–116%): re-export only works if the real drawback is very high.

**Disclaimer.** All yard, sales, repayment and transit figures come from a calibrated **simulator** (real CRSP vehicle profiles, CBK FX and KNBS seasonality; invented transactions). Tax rules, fees, destination duties and the drawback rate are **unverified assumptions**. Nothing here is evidence about your yard. Re-validate on your own DMS/iCMS ledgers before acting. See [limitations_and_assumptions.md](limitations_and_assumptions.md).

**Three next actions**
1. **Track actual clearing bills against CRSP-based estimates** for every import for 3 months (duty, excise, port, agent, KEBS). This replaces the placeholder fees and shows whether the CRSP method fits your real bills.
2. **Price hire purchase for 90+ DPD risk:** measure your own default rate by customer and deposit size, then set deposit, tenor and markup so margin after expected loss still beats cash (in the simulation, hire-purchase default rates of 16–19% remove roughly 40–70% of the margin on imports).
3. **Use SCT/RECTS transit for cross-border sales, not cleared re-export,** unless KRA confirms in writing a duty drawback at or above roughly 75% of the duties paid (the simulation's break-even ranged from 74% to over 100% by corridor). Confirm each destination's duty and transit rules with its revenue authority.
