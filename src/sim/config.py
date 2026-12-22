"""Simulation parameters. Everything here is an ASSUMPTION (synthetic data)."""
from datetime import date

SEED = 2026
N_ACQUISITIONS = 600
START_DATE = date(2024, 6, 1)      # first possible order_date
END_DATE = date(2026, 10, 31)      # last possible order_date
AS_OF_DATE = date(2026, 12, 22)    # "today": no sale/payment is observed after this

ROUTE_MIX = {"direct_import": 0.40, "jp_auction": 0.25, "local_trade_in": 0.25, "consignment": 0.10}
ROUTE_CCY = {"direct_import": "USD", "jp_auction": "JPY", "local_trade_in": "KES", "consignment": "KES"}
IMPORTED_ROUTES = {"direct_import", "jp_auction"}

PAYMENT_MIX = {
    "cash_full": 0.30, "hire_purchase": 0.25, "bank_sacco_finance": 0.20,
    "trade_in_top_up": 0.12, "layby": 0.08, "order_on_demand": 0.05,
}

# Lead time (days) order -> arrival, inclusive ranges
LEAD_DAYS = {"direct_import": (40, 75), "jp_auction": (35, 60), "local_trade_in": (1, 7), "consignment": (1, 7)}

# Vehicle pool (typical yard stock)
POOL_CRSP_RANGE = (800_000, 8_000_000)
POOL_MAX_ENGINE_CC = 4500
POOL_PRICE_DECAY_KES = 2_500_000        # weight ~ exp(-crsp / decay): cheaper cars sell more
AGE_YEARS_WEIGHTS = {3: 0.25, 5: 0.45, 7: 0.30}   # must be ages present in fct_landed_cost_reference

# Invoice (FOB-type) price as a share of the customs value for imported routes
INVOICE_SHARE_RANGE = (0.85, 0.97)
LOCAL_PRICE_NOISE = (0.90, 1.05)

# Resale margin on landed cost
MARGIN_MEAN, MARGIN_SD, MARGIN_MIN, MARGIN_MAX = 0.14, 0.05, 0.03, 0.30
CONSIGNMENT_COMMISSION = (0.05, 0.08)

# Days from arrival to sale: lognormal(median, sigma); on-demand orders are pre-sold
DAYS_TO_SALE = {
    "direct_import": (40, 0.8), "jp_auction": (40, 0.8),
    "local_trade_in": (30, 0.8), "consignment": (55, 0.8),
}
ON_DEMAND_DAYS = (0, 7)
SEASONALITY_CANDIDATES = 8

# Hire purchase
HP_DEPOSIT_RANGE = (0.45, 0.55)
HP_TENOR_RANGE = (6, 18)
HP_MONTHLY_MARKUP = 0.015             # flat markup per month on principal (assumed)
# Customer risk classes: (share, P(late) per instalment, P(missed) per instalment, P(default))
RISK_BANDS = {
    "low":    {"share": 0.70, "p_late": 0.05, "p_missed": 0.005, "p_default": 0.005},
    "medium": {"share": 0.22, "p_late": 0.25, "p_missed": 0.05,  "p_default": 0.06},
    "high":   {"share": 0.08, "p_late": 0.50, "p_missed": 0.15,  "p_default": 0.35},
}
GRACE_DAYS = 3                        # paid within grace => on_time
LATE_DELAY_RANGE = (4, 60)

# Other payment modes
BANK_DEPOSIT_RANGE = (0.20, 0.30)
BANK_TENOR_RANGE = (24, 60)           # customer's loan tenor; the yard receives one lump sum
BANK_DISBURSE_DAYS = (3, 21)
BANK_P_LATE, BANK_P_MISSED = 0.10, 0.005
LAYBY_DEPOSIT_RANGE = (0.20, 0.30)
LAYBY_TENOR_RANGE = (3, 6)
TOPUP_DEPOSIT_RANGE = (0.50, 0.70)    # trade-in credit + cash
TOPUP_DUE_DAYS = 30
ONDEMAND_DEPOSIT_RANGE = (0.30, 0.50)
ONDEMAND_DUE_DAYS = 7
SINGLE_P_LATE, SINGLE_P_MISSED = 0.10, 0.02

# Payment channel by mode; M-Pesa is not used for amounts above its per-transaction cap
MPESA_TXN_CAP_KES = 250_000
CHANNEL_MIX = {
    "hire_purchase": {"mpesa": 0.60, "bank": 0.30, "cash": 0.10},
    "layby": {"mpesa": 0.70, "bank": 0.20, "cash": 0.10},
    "trade_in_top_up": {"mpesa": 0.30, "bank": 0.50, "cash": 0.20},
    "order_on_demand": {"mpesa": 0.20, "bank": 0.70, "cash": 0.10},
    "bank_sacco_finance": {"bank": 1.0},
}

LOGBOOK_PENDING_TRANSFER_P = 0.15      # local trade-ins awaiting NTSA transfer
LOGBOOK_PENDING_REG_P = 0.10           # imports awaiting registration
