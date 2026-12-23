# Discount and Promotion Impact Analysis (Project 5)

End-to-end **Retail & E-Commerce Analytics** project measuring promotional uplift, margin impact, and baseline vs. promo performance across **Python**, **Oracle SQL / SQLite**, **Power BI**, and a live **interactive localhost web dashboard**.

## Project Highlights
- **Python ETL & Before/After Engine** (`python/etl_and_uplift_analysis.py`): Cleans raw transaction anomalies (duplicates, negative quantities, mixed `DD/MM/YYYY` & `YYYY-MM-DD` dates, missing regions, inconsistent discount flags) and computes before/after and baseline uplift metrics.
- **Oracle SQL Star Schema & Conditional Aggregation** (`sql/oracle/`): Production-ready Oracle 19c/21c DDL, `MERGE` load, `CASE WHEN` conditional aggregation queries, and BI views — verified to `0.00` percentage-point parity via `sql/verify_sql_parity.py`.
- **Key Edge Cases Explicitly Handled & Tested**:
  1. **Overlapping Promotions (`8` days):** Priority-rank primary attribution + `secondary_promo_id` prevents revenue double-counting while enabling isolated non-overlap uplift analysis.
  2. **Zero-Sales Days (`4` days):** Full 365-day `DIM_DATE` calendar spine left-join preserves `$0.00` days in baseline averages.
  3. **Outlier Days (`3` days):** Tukey `Q3 + 3.0 * IQR` and `z > 3.0` statistical flags expose both raw and outlier-adjusted uplift %.
- **Live Interactive Web Dashboard** (`app/server.py`): Zero-external-server Python HTTP + SQLite backend with Power BI-style slicers, before/after campaign comparison charts, daily trend timeline, edge-case toggles, and SQL parity explorer.

## Quick Start

```bash
# 1. Regenerate raw & processed data (optional - already pre-built)
python3 python/generate_dataset.py
python3 python/etl_and_uplift_analysis.py

# 2. Verify SQL vs Python parity & run edge-case unit tests
python3 sql/verify_sql_parity.py
python3 -m unittest discover -s tests -v

# 3. Launch the interactive localhost dashboard
python3 app/server.py
# Open http://localhost:8505 in your browser
```

## Directory Structure
- `data/raw/` & `data/processed/` — Raw messy CSVs, cleaned star-schema CSVs, `promo_uplift_summary.csv`, `retail_promo.db`
- `python/` — Dataset generator, ETL & uplift engine, Jupyter notebook (`discount_promotion_analysis.ipynb`)
- `sql/oracle/` — Oracle DDL, `MERGE` loader, conditional aggregation queries, analytical views
- `powerbi/` — DAX measures (`dax_measures.dax`), Power Query M (`power_query_m.pq`), build guide (`POWERBI_SETUP_GUIDE.md`)
- `docs/` — Problem statement & KPIs, ER star-schema diagram, data-quality report, methodology & test cases, insights summary
- `tests/` — Automated `unittest` suite validating all acceptance criteria and edge cases
- `app/` — Localhost web dashboard & JSON REST API
