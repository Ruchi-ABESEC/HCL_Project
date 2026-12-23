# Power BI Dashboard Build & Reconciliation Guide

> **Note:** `.pbix` files are proprietary binary archives generated only by Power BI Desktop (Windows). This folder provides the complete **DAX measure library** (`dax_measures.dax`), **Power Query M ingestion script** (`power_query_m.pq`), and the exact **visual specification** mirrored live in the project's interactive localhost web dashboard (`app/`).

## 1. Data Model (Star Schema)
Import the processed CSVs from `data/processed/` (or connect directly to `data/processed/retail_promo.db` via SQLite ODBC / Oracle via `sql/oracle/`):
- `fact_sales` (`clean_sales_transactions.csv`) — Many-to-One to `dim_date[order_date]`
- `fact_sales` — Many-to-One to `dim_product[product_id]`
- `fact_sales` — Many-to-One to `dim_promotion[promo_id]`
- `daily_performance` (`daily_performance.csv`) — One-to-One to `dim_date[order_date]`
- `promo_uplift_summary` (`promo_uplift_summary.csv`) — One-to-One to `dim_promotion[promo_id]`

## 2. Recommended Visual Pages & Drill-Downs
1. **Executive Overview (Promo vs Baseline)**
   - **KPI Cards:** Total Net Revenue (`$1,596,507.64`), Promo Revenue Share %, Overall Uplift vs Baseline %, Gross Margin %, Discount Cost (`$34,871.28`).
   - **Slicers:** `dim_date[month_name]`, `dim_product[category]`, `fact_sales[region]`, `fact_sales[channel]`, `dim_promotion[promo_name]`.
   - **Visuals:** Daily Net Revenue trend line overlaid with shaded Promo Windows & Outlier markers; Clustered Bar Chart comparing Promo Avg Daily Rev vs Pre-Promo vs Full-Year Baseline.
2. **Campaign Uplift & Edge-Case Audit**
   - **Matrix Drill-Down:** `Category -> Subcategory -> Product` showing Promo vs Non-Promo Units, Revenue, and Margin %.
   - **Outlier & Overlap Comparison:** Side-by-side Uplift % (All Days vs Excl. Outliers vs Excl. Overlaps).
   - **Zero-Sales Day Table:** Filtered to `daily_performance[is_zero_sales_day] = 1` verifying all 4 zero-sales days (`2025-02-16`, `2025-04-27`, `2025-07-13`, `2025-10-19`) remain in baseline denominators.
