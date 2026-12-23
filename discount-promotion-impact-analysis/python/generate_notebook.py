"""Generate the interactive Jupyter Notebook for Discount & Promotion Impact Analysis."""

from __future__ import annotations

import os
import nbformat as nbf

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NB_PATH = os.path.join(BASE_DIR, "python", "discount_promotion_analysis.ipynb")


def build_notebook() -> None:
    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(
            "# Discount and Promotion Impact Analysis (Project 5)\n\n"
            "End-to-end Python notebook covering:\n"
            "1. Raw retail data ingestion & cleaning audit\n"
            "2. Calendar spine & zero-sales day preservation\n"
            "3. Overlapping promotion attribution & outlier detection\n"
            "4. Before/During/After & non-promo baseline uplift calculations\n"
            "5. SQLite/Oracle SQL conditional aggregation verification"
        ),
        nbf.v4.new_code_cell(
            "import os, sqlite3\n"
            "import pandas as pd\n"
            "import numpy as np\n\n"
            "from etl_and_uplift_analysis import (\n"
            "    clean_data, build_dim_date, build_daily_performance, compute_before_after_uplift\n"
            ")\n\n"
            "sales_df, products_df, promos_df, audit = clean_data()\n"
            "print('Cleaning Audit:', audit)\n"
            "sales_df.head()"
        ),
        nbf.v4.new_code_cell(
            "dim_date = build_dim_date(promos_df)\n"
            "daily_perf, edge_stats = build_daily_performance(sales_df, dim_date)\n"
            "print('Edge Case Summary:', edge_stats)\n"
            "daily_perf[daily_perf['is_zero_sales_day'] == 1][['order_date', 'is_promo_calendar_day', 'active_promo_ids', 'total_net_revenue']]"
        ),
        nbf.v4.new_code_cell(
            "uplift_df = compute_before_after_uplift(sales_df, dim_date, daily_perf, promos_df)\n"
            "uplift_df[[\n"
            "    'promo_id', 'promo_name', 'target_category', 'discount_pct',\n"
            "    'promo_avg_daily_rev', 'pre_avg_daily_rev', 'baseline_avg_daily_rev',\n"
            "    'uplift_vs_pre_pct', 'uplift_vs_baseline_pct', 'uplift_excl_outliers_pct',\n"
            "    'margin_uplift_vs_baseline_pct', 'incremental_margin'\n"
            "]]"
        ),
        nbf.v4.new_code_cell(
            "# Compare Outlier Impact on Cyber Week & Holiday Campaigns\n"
            "uplift_df[['promo_id', 'promo_name', 'outlier_days_in_window', 'uplift_vs_baseline_pct', 'uplift_excl_outliers_pct']]"
        ),
        nbf.v4.new_code_cell(
            "# Verify Conditional Aggregation directly against SQLite Star Schema\n"
            "db_path = os.path.join('..', 'data', 'processed', 'retail_promo.db')\n"
            "conn = sqlite3.connect(db_path)\n"
            "pd.read_sql_query('''\n"
            "SELECT\n"
            "    category,\n"
            "    SUM(CASE WHEN discount_flag = 1 THEN 1 ELSE 0 END) AS promo_orders,\n"
            "    SUM(CASE WHEN discount_flag = 0 THEN 1 ELSE 0 END) AS non_promo_orders,\n"
            "    ROUND(SUM(CASE WHEN discount_flag = 1 THEN net_amount ELSE 0 END), 2) AS promo_revenue,\n"
            "    ROUND(SUM(CASE WHEN discount_flag = 0 THEN net_amount ELSE 0 END), 2) AS non_promo_revenue\n"
            "FROM fact_sales\n"
            "GROUP BY category\n"
            "ORDER BY promo_revenue DESC\n"
            "''', conn)"
        ),
    ]
    nb["cells"] = cells
    with open(NB_PATH, "w", encoding="utf-8") as f:
        nbf.write(nb, f)
    print(f"Notebook written to {NB_PATH}")


if __name__ == "__main__":
    build_notebook()
