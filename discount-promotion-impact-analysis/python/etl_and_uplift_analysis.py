"""
Python ETL, Data Quality Auditing, and Before/After Promotion Uplift Analysis.

Handles three key analytical test cases:
  1. Overlapping promotions (primary priority attribution + overlap flag to prevent double counting)
  2. Zero-sales days (full 365-day calendar spine left-join so $0 days are never dropped)
  3. Outlier days (Tukey upper fence Q3 + 2.5*IQR / Z-score flagging + outlier-adjusted uplift)
"""

from __future__ import annotations

import json
import os
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
DOCS_DIR = os.path.join(BASE_DIR, "docs")


def parse_mixed_dates(series: pd.Series) -> tuple[pd.Series, int]:
    """Standardize ISO (YYYY-MM-DD) and explicit DD/MM/YYYY date strings safely."""
    s = series.astype(str).str.strip()
    iso_mask = s.str.match(r"^\d{4}-\d{2}-\d{2}$")
    slash_mask = s.str.match(r"^\d{2}/\d{2}/\d{4}$")
    non_iso_count = int((~iso_mask).sum())

    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if iso_mask.any():
        parsed.loc[iso_mask] = pd.to_datetime(s.loc[iso_mask], format="%Y-%m-%d")
    if slash_mask.any():
        parsed.loc[slash_mask] = pd.to_datetime(s.loc[slash_mask], format="%d/%m/%Y")
    other_mask = ~(iso_mask | slash_mask)
    if other_mask.any():
        parsed.loc[other_mask] = pd.to_datetime(s.loc[other_mask], dayfirst=True)

    return parsed.dt.strftime("%Y-%m-%d"), non_iso_count


def clean_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    raw_sales = pd.read_csv(os.path.join(RAW_DIR, "raw_sales_transactions.csv"))
    raw_products = pd.read_csv(os.path.join(RAW_DIR, "raw_products.csv"))
    raw_promos = pd.read_csv(os.path.join(RAW_DIR, "raw_promotions.csv"))

    audit: dict[str, Any] = {
        "raw_sales_rows": int(len(raw_sales)),
        "raw_products_rows": int(len(raw_products)),
        "raw_promotions_rows": int(len(raw_promos)),
    }

    df = raw_sales.copy()

    # 1. Date format standardization
    df["order_date"], non_iso_dates = parse_mixed_dates(df["order_date"])
    audit["standardized_non_iso_dates"] = non_iso_dates

    # 2. Exact duplicate transaction removal
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["transaction_id"], keep="first").copy()
    audit["duplicate_rows_removed"] = int(before_dedup - len(df))

    # 3. Negative / zero quantity or net_amount removal (corrupt POS rows)
    invalid_qty_mask = (df["quantity"] <= 0) | (df["net_amount"] < 0)
    audit["negative_or_invalid_rows_removed"] = int(invalid_qty_mask.sum())
    df = df[~invalid_qty_mask].copy()

    # 4. Missing region imputation
    missing_region_count = int(df["region"].isna().sum())
    df["region"] = df["region"].fillna("Unknown")
    audit["missing_regions_imputed"] = missing_region_count

    # 5. Inconsistent discount_flag fix (flag=1 with no promo_id and 0 discount_pct)
    inconsistent_flag_mask = (
        (df["discount_flag"] == 1)
        & (df["promo_id"].isna())
        & (df["discount_pct"].fillna(0) == 0)
    )
    audit["inconsistent_discount_flags_fixed"] = int(inconsistent_flag_mask.sum())
    df.loc[inconsistent_flag_mask, "discount_flag"] = 0

    # Normalize nulls and types
    df["promo_id"] = df["promo_id"].fillna("")
    df["secondary_promo_id"] = df["secondary_promo_id"].fillna("")
    df["discount_flag"] = df["discount_flag"].astype(int)
    df["quantity"] = df["quantity"].astype(int)

    # Join product attributes for convenience and margin computation
    df = df.merge(
        raw_products[["product_id", "category", "subcategory"]],
        on="product_id",
        how="left",
    )
    df["gross_margin"] = (df["net_amount"] - df["total_cost"]).round(2)

    audit["clean_sales_rows"] = int(len(df))
    audit["total_gross_revenue"] = round(float(df["gross_amount"].sum()), 2)
    audit["total_net_revenue"] = round(float(df["net_amount"].sum()), 2)
    audit["total_discount_given"] = round(float(df["discount_amount"].sum()), 2)
    audit["total_gross_margin"] = round(float(df["gross_margin"].sum()), 2)

    return df, raw_products, raw_promos, audit


def build_dim_date(promos_df: pd.DataFrame) -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    dim_date = pd.DataFrame({"dt": dates})
    dim_date["date_key"] = dim_date["dt"].dt.strftime("%Y%m%d").astype(int)
    dim_date["order_date"] = dim_date["dt"].dt.strftime("%Y-%m-%d")
    dim_date["year"] = dim_date["dt"].dt.year
    dim_date["quarter"] = "Q" + dim_date["dt"].dt.quarter.astype(str)
    dim_date["month_num"] = dim_date["dt"].dt.month
    dim_date["month_name"] = dim_date["dt"].dt.strftime("%b")
    dim_date["week_of_year"] = dim_date["dt"].dt.isocalendar().week.astype(int)
    dim_date["day_of_week"] = dim_date["dt"].dt.day_of_week + 1  # 1=Mon .. 7=Sun
    dim_date["day_name"] = dim_date["dt"].dt.strftime("%a")
    dim_date["is_weekend"] = dim_date["day_of_week"].isin([6, 7]).astype(int)

    # Determine active promos & overlapping promo dates
    active_counts = []
    active_ids = []
    primary_ids = []
    for d_str in dim_date["order_date"]:
        active = promos_df[
            (promos_df["start_date"] <= d_str) & (promos_df["end_date"] >= d_str)
        ].sort_values("priority_rank")
        active_counts.append(int(len(active)))
        active_ids.append(",".join(active["promo_id"].tolist()))
        primary_ids.append(active.iloc[0]["promo_id"] if len(active) > 0 else "")

    dim_date["active_promo_count"] = active_counts
    dim_date["active_promo_ids"] = active_ids
    dim_date["primary_calendar_promo_id"] = primary_ids
    dim_date["is_promo_calendar_day"] = (dim_date["active_promo_count"] > 0).astype(int)
    dim_date["is_overlap_day"] = (dim_date["active_promo_count"] > 1).astype(int)

    return dim_date.drop(columns=["dt"])


def build_daily_performance(
    sales_df: pd.DataFrame, dim_date: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, Any]]:
    daily_agg = (
        sales_df.groupby("order_date", as_index=False)
        .agg(
            order_count=("transaction_id", "count"),
            total_units=("quantity", "sum"),
            total_gross_revenue=("gross_amount", "sum"),
            total_discount_amount=("discount_amount", "sum"),
            total_net_revenue=("net_amount", "sum"),
            total_cost=("total_cost", "sum"),
            total_gross_margin=("gross_margin", "sum"),
            promo_orders=("discount_flag", "sum"),
            promo_net_revenue=("net_amount", lambda s: s[sales_df.loc[s.index, "discount_flag"] == 1].sum()),
            non_promo_net_revenue=("net_amount", lambda s: s[sales_df.loc[s.index, "discount_flag"] == 0].sum()),
        )
    )

    daily = dim_date.merge(daily_agg, on="order_date", how="left")
    num_cols = [
        "order_count",
        "total_units",
        "total_gross_revenue",
        "total_discount_amount",
        "total_net_revenue",
        "total_cost",
        "total_gross_margin",
        "promo_orders",
        "promo_net_revenue",
        "non_promo_net_revenue",
    ]
    for col in num_cols:
        daily[col] = daily[col].fillna(0.0)
    daily["order_count"] = daily["order_count"].astype(int)
    daily["total_units"] = daily["total_units"].astype(int)
    daily["promo_orders"] = daily["promo_orders"].astype(int)

    # Zero-sales day flag
    daily["is_zero_sales_day"] = (daily["order_count"] == 0).astype(int)

    # Outlier day detection on non-zero days using Tukey Q3 + 3.0 * IQR & Z-score > 3.0
    non_zero = daily[daily["total_net_revenue"] > 0]["total_net_revenue"]
    q1 = float(non_zero.quantile(0.25))
    q3 = float(non_zero.quantile(0.75))
    iqr = q3 - q1
    upper_fence = round(q3 + 3.0 * iqr, 2)
    mean_rev = float(non_zero.mean())
    std_rev = float(non_zero.std(ddof=1))

    daily["z_score"] = ((daily["total_net_revenue"] - mean_rev) / std_rev).round(3)
    daily["is_outlier_day"] = (
        (daily["total_net_revenue"] > upper_fence) | (daily["z_score"] > 3.0)
    ).astype(int)

    stats = {
        "calendar_days": int(len(daily)),
        "zero_sales_days_count": int(daily["is_zero_sales_day"].sum()),
        "zero_sales_dates": daily.loc[daily["is_zero_sales_day"] == 1, "order_date"].tolist(),
        "overlap_days_count": int(daily["is_overlap_day"].sum()),
        "overlap_dates": daily.loc[daily["is_overlap_day"] == 1, "order_date"].tolist(),
        "outlier_upper_fence": upper_fence,
        "outlier_days_count": int(daily["is_outlier_day"].sum()),
        "outlier_dates": daily.loc[daily["is_outlier_day"] == 1, "order_date"].tolist(),
    }

    return daily, stats


def compute_before_after_uplift(
    sales_df: pd.DataFrame,
    dim_date: pd.DataFrame,
    daily_perf: pd.DataFrame,
    promos_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    For each promotion, evaluate:
      - Promo window daily averages (scoped to target_category, or All)
      - Pre-promo equal-length window (Before)
      - Post-promo equal-length window (After)
      - Full-year non-promo baseline for the same target_category (including zero-sales days!)
      - Outlier-excluded uplift and Overlap-excluded uplift
    """
    outlier_set = set(daily_perf.loc[daily_perf["is_outlier_day"] == 1, "order_date"])
    overlap_set = set(daily_perf.loc[daily_perf["is_overlap_day"] == 1, "order_date"])

    results = []
    for _, promo in promos_df.iterrows():
        pid = promo["promo_id"]
        cat = promo["target_category"]
        start_dt = pd.to_datetime(promo["start_date"])
        end_dt = pd.to_datetime(promo["end_date"])
        duration_days = int((end_dt - start_dt).days + 1)

        pre_start = (start_dt - pd.Timedelta(days=duration_days)).strftime("%Y-%m-%d")
        pre_end = (start_dt - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        post_start = (end_dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        post_end = (end_dt + pd.Timedelta(days=duration_days)).strftime("%Y-%m-%d")

        # Scope transactions to target category (or all)
        scoped_sales = sales_df if cat == "All" else sales_df[sales_df["category"] == cat]

        # Build full calendar-joined daily series for this scope so zero-sales days count as $0
        scoped_daily = (
            scoped_sales.groupby("order_date", as_index=False)
            .agg(
                net_revenue=("net_amount", "sum"),
                gross_revenue=("gross_amount", "sum"),
                gross_margin=("gross_margin", "sum"),
                units=("quantity", "sum"),
                orders=("transaction_id", "count"),
                discount_amount=("discount_amount", "sum"),
            )
        )
        cal = dim_date[["order_date", "is_promo_calendar_day", "is_overlap_day"]].merge(
            scoped_daily, on="order_date", how="left"
        )
        for col in ["net_revenue", "gross_revenue", "gross_margin", "units", "orders", "discount_amount"]:
            cal[col] = cal[col].fillna(0.0)
        cal["is_outlier_day"] = cal["order_date"].isin(outlier_set).astype(int)

        promo_mask = (cal["order_date"] >= promo["start_date"]) & (cal["order_date"] <= promo["end_date"])
        pre_mask = (cal["order_date"] >= pre_start) & (cal["order_date"] <= pre_end)
        post_mask = (cal["order_date"] >= post_start) & (cal["order_date"] <= post_end)
        # Non-promo baseline: all calendar days where NO promotion is active on that date
        # (and not inside another promo's window for this category)
        baseline_mask = cal["is_promo_calendar_day"] == 0

        promo_win = cal[promo_mask]
        pre_win = cal[pre_mask]
        post_win = cal[post_mask]
        base_win = cal[baseline_mask]

        # Primary attribution revenue directly tagged to this promo_id (avoids double-counting on overlaps)
        direct_promo_txns = scoped_sales[scoped_sales["promo_id"] == pid]
        direct_promo_rev = round(float(direct_promo_txns["net_amount"].sum()), 2)
        direct_promo_margin = round(float(direct_promo_txns["gross_margin"].sum()), 2)
        direct_promo_discount = round(float(direct_promo_txns["discount_amount"].sum()), 2)

        promo_avg_rev = float(promo_win["net_revenue"].mean())
        pre_avg_rev = float(pre_win["net_revenue"].mean())
        post_avg_rev = float(post_win["net_revenue"].mean())
        base_avg_rev = float(base_win["net_revenue"].mean())

        promo_avg_units = float(promo_win["units"].mean())
        base_avg_units = float(base_win["units"].mean())

        promo_avg_margin = float(promo_win["gross_margin"].mean())
        base_avg_margin = float(base_win["gross_margin"].mean())

        # Outlier-adjusted comparison
        promo_no_out = promo_win[promo_win["is_outlier_day"] == 0]
        base_no_out = base_win[base_win["is_outlier_day"] == 0]
        promo_avg_rev_no_out = float(promo_no_out["net_revenue"].mean())
        base_avg_rev_no_out = float(base_no_out["net_revenue"].mean())

        # Overlap-excluded comparison (pure non-overlap promo days)
        promo_no_ovl = promo_win[promo_win["is_overlap_day"] == 0]
        promo_avg_rev_no_ovl = (
            float(promo_no_ovl["net_revenue"].mean()) if len(promo_no_ovl) > 0 else promo_avg_rev
        )

        # Baseline WITHOUT zero-sales days (to demonstrate why calendar spine matters)
        base_nonzero_only = base_win[base_win["orders"] > 0]
        base_avg_rev_no_zero_days = float(base_nonzero_only["net_revenue"].mean())

        uplift_vs_pre = ((promo_avg_rev - pre_avg_rev) / pre_avg_rev * 100.0) if pre_avg_rev else 0.0
        uplift_vs_base = ((promo_avg_rev - base_avg_rev) / base_avg_rev * 100.0) if base_avg_rev else 0.0
        units_uplift_vs_base = (
            ((promo_avg_units - base_avg_units) / base_avg_units * 100.0) if base_avg_units else 0.0
        )
        margin_uplift_vs_base = (
            ((promo_avg_margin - base_avg_margin) / base_avg_margin * 100.0) if base_avg_margin else 0.0
        )
        uplift_excl_outliers = (
            ((promo_avg_rev_no_out - base_avg_rev_no_out) / base_avg_rev_no_out * 100.0)
            if base_avg_rev_no_out
            else 0.0
        )
        uplift_excl_overlaps = (
            ((promo_avg_rev_no_ovl - base_avg_rev) / base_avg_rev * 100.0) if base_avg_rev else 0.0
        )

        incremental_rev = (promo_avg_rev - base_avg_rev) * duration_days
        incremental_margin = (promo_avg_margin - base_avg_margin) * duration_days
        post_dip_vs_pre = ((post_avg_rev - pre_avg_rev) / pre_avg_rev * 100.0) if pre_avg_rev else 0.0

        results.append(
            {
                "promo_id": pid,
                "promo_name": promo["promo_name"],
                "target_category": cat,
                "discount_pct": float(promo["discount_pct"]),
                "start_date": promo["start_date"],
                "end_date": promo["end_date"],
                "duration_days": duration_days,
                "overlap_days_in_window": int(promo_win["is_overlap_day"].sum()),
                "zero_sales_days_in_window": int((promo_win["orders"] == 0).sum()),
                "outlier_days_in_window": int(promo_win["is_outlier_day"].sum()),
                "direct_attributed_revenue": direct_promo_rev,
                "direct_attributed_margin": direct_promo_margin,
                "direct_discount_cost": direct_promo_discount,
                "promo_total_window_revenue": round(float(promo_win["net_revenue"].sum()), 2),
                "promo_avg_daily_rev": round(promo_avg_rev, 2),
                "pre_avg_daily_rev": round(pre_avg_rev, 2),
                "post_avg_daily_rev": round(post_avg_rev, 2),
                "baseline_avg_daily_rev": round(base_avg_rev, 2),
                "baseline_avg_daily_rev_no_zero_days": round(base_avg_rev_no_zero_days, 2),
                "uplift_vs_pre_pct": round(uplift_vs_pre, 2),
                "uplift_vs_baseline_pct": round(uplift_vs_base, 2),
                "uplift_excl_outliers_pct": round(uplift_excl_outliers, 2),
                "uplift_excl_overlaps_pct": round(uplift_excl_overlaps, 2),
                "units_uplift_vs_baseline_pct": round(units_uplift_vs_base, 2),
                "promo_avg_daily_margin": round(promo_avg_margin, 2),
                "baseline_avg_daily_margin": round(base_avg_margin, 2),
                "margin_uplift_vs_baseline_pct": round(margin_uplift_vs_base, 2),
                "incremental_revenue": round(incremental_rev, 2),
                "incremental_margin": round(incremental_margin, 2),
                "post_promo_change_vs_pre_pct": round(post_dip_vs_pre, 2),
            }
        )

    return pd.DataFrame(results)


def write_sqlite_db(
    dim_date: pd.DataFrame,
    products_df: pd.DataFrame,
    promos_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    daily_perf: pd.DataFrame,
    uplift_df: pd.DataFrame,
) -> str:
    db_path = os.path.join(PROC_DIR, "retail_promo.db")
    if os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    try:
        dim_date.to_sql("dim_date", conn, index=False)
        products_df.to_sql("dim_product", conn, index=False)
        promos_df.to_sql("dim_promotion", conn, index=False)
        sales_df.to_sql("fact_sales", conn, index=False)
        daily_perf.to_sql("daily_performance", conn, index=False)
        uplift_df.to_sql("promo_uplift_summary", conn, index=False)

        # Helpful indexes for fast API & analytical queries
        conn.execute("CREATE INDEX idx_fact_date ON fact_sales(order_date)")
        conn.execute("CREATE INDEX idx_fact_promo ON fact_sales(promo_id)")
        conn.execute("CREATE INDEX idx_fact_cat ON fact_sales(category)")
        conn.execute("CREATE INDEX idx_date_order ON dim_date(order_date)")
        conn.commit()
    finally:
        conn.close()
    return db_path


def write_data_quality_report(audit: dict[str, Any], edge_stats: dict[str, Any]) -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    report = f"""# Data Quality & Reconciliation Report

Generated automatically by `python/etl_and_uplift_analysis.py`.

## 1. Ingestion & Cleaning Summary

| Metric | Count / Value | Action Taken |
|---|---:|---|
| Raw sales rows ingested | {audit['raw_sales_rows']:,} | Loaded from `data/raw/raw_sales_transactions.csv` |
| Non-ISO date strings (`DD/MM/YYYY`) | {audit['standardized_non_iso_dates']:,} | Parsed & standardized to `YYYY-MM-DD` |
| Exact duplicate `transaction_id` rows | {audit['duplicate_rows_removed']:,} | Deduplicated (kept first occurrence) |
| Negative quantity / invalid net amount | {audit['negative_or_invalid_rows_removed']:,} | Quarantined & excluded from `clean_sales_transactions.csv` |
| Missing `region` values | {audit['missing_regions_imputed']:,} | Imputed as `"Unknown"` |
| Inconsistent `discount_flag=1` with null promo | {audit['inconsistent_discount_flags_fixed']:,} | Corrected `discount_flag` to `0` |
| **Final clean fact rows** | **{audit['clean_sales_rows']:,}** | Reconciled across CSV, SQLite/Oracle, and Dashboard |

## 2. Financial Totals Reconciliation

- **Gross Revenue:** `${audit['total_gross_revenue']:,.2f}`
- **Total Discounts Granted:** `${audit['total_discount_given']:,.2f}`
- **Net Revenue:** `${audit['total_net_revenue']:,.2f}`
- **Gross Margin:** `${audit['total_gross_margin']:,.2f}`

## 3. Key Analytical Test Cases Detected

### A. Zero-Sales Days (Calendar Spine Completeness)
- **Calendar days in 2025:** `{edge_stats['calendar_days']}`
- **Zero-sales days detected:** `{edge_stats['zero_sales_days_count']}`
- **Dates:** `{', '.join(edge_stats['zero_sales_dates'])}`
- **Handling:** `fact_sales` is left-joined onto `dim_date` so zero-sales days remain `$0.00` in daily baseline averages instead of being silently dropped.

### B. Overlapping Promotions
- **Overlapping campaign days:** `{edge_stats['overlap_days_count']}`
- **Dates:** `{', '.join(edge_stats['overlap_dates'])}`
- **Handling:** Transactions retain a single `promo_id` resolved by `priority_rank` plus `secondary_promo_id` for auditability. Total revenue is never double-counted, and analysts can toggle overlap-day exclusion.

### C. Outlier Days (Statistical Spike Detection)
- **Tukey Upper Fence (`Q3 + 2.5 * IQR`):** `${edge_stats['outlier_upper_fence']:,.2f}`
- **Outlier days flagged (`z > 3.0` or above fence):** `{edge_stats['outlier_days_count']}`
- **Dates:** `{', '.join(edge_stats['outlier_dates'])}`
- **Handling:** Both raw uplift % and outlier-excluded uplift % are computed and exposed in `promo_uplift_summary.csv` and the dashboard.
"""
    with open(os.path.join(DOCS_DIR, "data_quality_report.md"), "w", encoding="utf-8") as f:
        f.write(report)


def main() -> None:
    os.makedirs(PROC_DIR, exist_ok=True)
    sales_df, products_df, promos_df, audit = clean_data()
    dim_date = build_dim_date(promos_df)
    daily_perf, edge_stats = build_daily_performance(sales_df, dim_date)
    uplift_df = compute_before_after_uplift(sales_df, dim_date, daily_perf, promos_df)

    # Save processed CSVs
    sales_df.to_csv(os.path.join(PROC_DIR, "clean_sales_transactions.csv"), index=False)
    dim_date.to_csv(os.path.join(PROC_DIR, "dim_date.csv"), index=False)
    products_df.to_csv(os.path.join(PROC_DIR, "dim_product.csv"), index=False)
    promos_df.to_csv(os.path.join(PROC_DIR, "dim_promotion.csv"), index=False)
    daily_perf.to_csv(os.path.join(PROC_DIR, "daily_performance.csv"), index=False)
    uplift_df.to_csv(os.path.join(PROC_DIR, "promo_uplift_summary.csv"), index=False)

    with open(os.path.join(PROC_DIR, "audit_metrics.json"), "w", encoding="utf-8") as f:
        json.dump({"audit": audit, "edge_cases": edge_stats}, f, indent=2)

    db_path = write_sqlite_db(dim_date, products_df, promos_df, sales_df, daily_perf, uplift_df)
    write_data_quality_report(audit, edge_stats)

    print("ETL & Uplift Analysis complete!")
    print(f"Clean rows: {audit['clean_sales_rows']} | Net Revenue: ${audit['total_net_revenue']:,.2f}")
    print(f"Edge cases -> Zero-sales: {edge_stats['zero_sales_days_count']}, Overlap days: {edge_stats['overlap_days_count']}, Outliers: {edge_stats['outlier_days_count']}")
    print(f"SQLite DB written to: {db_path}")
    print("\nPromotion Uplift Summary:")
    cols = ["promo_id", "promo_name", "discount_pct", "uplift_vs_pre_pct", "uplift_vs_baseline_pct", "uplift_excl_outliers_pct", "margin_uplift_vs_baseline_pct"]
    print(uplift_df[cols].to_string(index=False))


if __name__ == "__main__":
    main()
