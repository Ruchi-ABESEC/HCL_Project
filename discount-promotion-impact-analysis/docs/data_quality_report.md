# Data Quality & Reconciliation Report

Generated automatically by `python/etl_and_uplift_analysis.py`.

## 1. Ingestion & Cleaning Summary

| Metric | Count / Value | Action Taken |
|---|---:|---|
| Raw sales rows ingested | 10,955 | Loaded from `data/raw/raw_sales_transactions.csv` |
| Non-ISO date strings (`DD/MM/YYYY`) | 8 | Parsed & standardized to `YYYY-MM-DD` |
| Exact duplicate `transaction_id` rows | 18 | Deduplicated (kept first occurrence) |
| Negative quantity / invalid net amount | 12 | Quarantined & excluded from `clean_sales_transactions.csv` |
| Missing `region` values | 10 | Imputed as `"Unknown"` |
| Inconsistent `discount_flag=1` with null promo | 6 | Corrected `discount_flag` to `0` |
| **Final clean fact rows** | **10,925** | Reconciled across CSV, SQLite/Oracle, and Dashboard |

## 2. Financial Totals Reconciliation

- **Gross Revenue:** `$1,631,378.92`
- **Total Discounts Granted:** `$34,871.28`
- **Net Revenue:** `$1,596,507.64`
- **Gross Margin:** `$894,622.04`

## 3. Key Analytical Test Cases Detected

### A. Zero-Sales Days (Calendar Spine Completeness)
- **Calendar days in 2025:** `365`
- **Zero-sales days detected:** `4`
- **Dates:** `2025-02-16, 2025-04-27, 2025-07-13, 2025-10-19`
- **Handling:** `fact_sales` is left-joined onto `dim_date` so zero-sales days remain `$0.00` in daily baseline averages instead of being silently dropped.

### B. Overlapping Promotions
- **Overlapping campaign days:** `8`
- **Dates:** `2025-03-20, 2025-03-21, 2025-03-22, 2025-03-23, 2025-11-28, 2025-11-29, 2025-11-30, 2025-12-01`
- **Handling:** Transactions retain a single `promo_id` resolved by `priority_rank` plus `secondary_promo_id` for auditability. Total revenue is never double-counted, and analysts can toggle overlap-day exclusion.

### C. Outlier Days (Statistical Spike Detection)
- **Tukey Upper Fence (`Q3 + 2.5 * IQR`):** `$10,130.87`
- **Outlier days flagged (`z > 3.0` or above fence):** `3`
- **Dates:** `2025-06-12, 2025-08-19, 2025-11-29`
- **Handling:** Both raw uplift % and outlier-excluded uplift % are computed and exposed in `promo_uplift_summary.csv` and the dashboard.
