"""
Verify exact numerical parity between Python ETL outputs (CSV)
and SQL conditional aggregation queries running on retail_promo.db (SQLite).
"""

from __future__ import annotations

import os
import sqlite3
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")


def verify() -> None:
    db_path = os.path.join(PROC_DIR, "retail_promo.db")
    conn = sqlite3.connect(db_path)

    # 1. Verify overall conditional aggregation split
    q_split = """
    SELECT
        COUNT(*) AS total_orders,
        SUM(CASE WHEN discount_flag = 1 THEN 1 ELSE 0 END) AS promo_orders,
        SUM(CASE WHEN discount_flag = 0 THEN 1 ELSE 0 END) AS non_promo_orders,
        ROUND(SUM(CASE WHEN discount_flag = 1 THEN net_amount ELSE 0 END), 2) AS promo_rev,
        ROUND(SUM(CASE WHEN discount_flag = 0 THEN net_amount ELSE 0 END), 2) AS non_promo_rev,
        ROUND(SUM(net_amount), 2) AS total_rev
    FROM fact_sales;
    """
    sql_split = pd.read_sql_query(q_split, conn).iloc[0]
    csv_sales = pd.read_csv(os.path.join(PROC_DIR, "clean_sales_transactions.csv"))

    assert int(sql_split["total_orders"]) == len(csv_sales), "Order count mismatch!"
    assert abs(float(sql_split["total_rev"]) - float(csv_sales["net_amount"].sum())) < 0.05, "Total revenue mismatch!"

    # 2. Verify promotion before/after & baseline uplift via SQL conditional aggregation
    q_uplift = """
    WITH daily_cat AS (
        SELECT
            d.order_date,
            d.is_promo_calendar_day,
            p.category,
            COALESCE(SUM(f.net_amount), 0.0) AS net_revenue
        FROM dim_date d
        CROSS JOIN (SELECT DISTINCT category FROM dim_product) p
        LEFT JOIN fact_sales f
               ON f.order_date = d.order_date
              AND f.category = p.category
        GROUP BY d.order_date, d.is_promo_calendar_day, p.category
    ),
    scoped AS (
        SELECT
            pr.promo_id,
            pr.start_date,
            pr.end_date,
            CAST(julianday(pr.end_date) - julianday(pr.start_date) + 1 AS INTEGER) AS duration_days,
            dc.order_date,
            dc.is_promo_calendar_day,
            SUM(dc.net_revenue) AS net_revenue
        FROM dim_promotion pr
        JOIN daily_cat dc
          ON (pr.target_category = 'All' OR dc.category = pr.target_category)
        GROUP BY
            pr.promo_id, pr.start_date, pr.end_date,
            dc.order_date, dc.is_promo_calendar_day
    )
    SELECT
        promo_id,
        ROUND(AVG(CASE WHEN order_date BETWEEN start_date AND end_date THEN net_revenue END), 2) AS sql_promo_avg,
        ROUND(AVG(CASE WHEN order_date BETWEEN date(start_date, '-' || duration_days || ' days') AND date(start_date, '-1 day') THEN net_revenue END), 2) AS sql_pre_avg,
        ROUND(AVG(CASE WHEN is_promo_calendar_day = 0 THEN net_revenue END), 2) AS sql_baseline_avg,
        ROUND(
            100.0 * (
                AVG(CASE WHEN order_date BETWEEN start_date AND end_date THEN net_revenue END)
                - AVG(CASE WHEN is_promo_calendar_day = 0 THEN net_revenue END)
            ) / AVG(CASE WHEN is_promo_calendar_day = 0 THEN net_revenue END),
            2
        ) AS sql_uplift_vs_baseline_pct
    FROM scoped
    GROUP BY promo_id
    ORDER BY promo_id;
    """
    sql_uplift = pd.read_sql_query(q_uplift, conn)
    py_uplift = pd.read_csv(os.path.join(PROC_DIR, "promo_uplift_summary.csv")).sort_values("promo_id")

    merged = py_uplift.merge(sql_uplift, on="promo_id")
    merged["diff"] = (merged["uplift_vs_baseline_pct"] - merged["sql_uplift_vs_baseline_pct"]).abs()

    max_diff = float(merged["diff"].max())
    assert max_diff <= 0.02, f"SQL vs Python uplift discrepancy: {max_diff}"

    # 3. Verify zero-sales days on calendar spine
    q_zero = """
    SELECT COUNT(*) AS zero_days
    FROM dim_date d
    LEFT JOIN fact_sales f ON d.order_date = f.order_date
    GROUP BY d.order_date
    HAVING COUNT(f.transaction_id) = 0;
    """
    zero_rows = pd.read_sql_query(q_zero, conn)
    assert len(zero_rows) == 4, f"Expected 4 zero-sales days, found {len(zero_rows)}"

    conn.close()
    print("SQL vs Python Reconciliation PASSED (max uplift diff =", max_diff, "percentage points)")
    print(merged[["promo_id", "promo_avg_daily_rev", "sql_promo_avg", "uplift_vs_baseline_pct", "sql_uplift_vs_baseline_pct", "diff"]].to_string(index=False))


if __name__ == "__main__":
    verify()
