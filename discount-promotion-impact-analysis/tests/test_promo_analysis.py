"""Automated tests for Discount and Promotion Impact Analysis edge cases & acceptance criteria."""

from __future__ import annotations

import json
import os
import sqlite3
import unittest
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")


class TestPromoImpactAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sales = pd.read_csv(os.path.join(PROC_DIR, "clean_sales_transactions.csv"))
        cls.dim_date = pd.read_csv(os.path.join(PROC_DIR, "dim_date.csv"))
        cls.daily = pd.read_csv(os.path.join(PROC_DIR, "daily_performance.csv"))
        cls.uplift = pd.read_csv(os.path.join(PROC_DIR, "promo_uplift_summary.csv"))
        with open(os.path.join(PROC_DIR, "audit_metrics.json"), encoding="utf-8") as f:
            cls.audit_json = json.load(f)
        cls.conn = sqlite3.connect(os.path.join(PROC_DIR, "retail_promo.db"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()

    def test_data_cleaning_removed_anomalies(self) -> None:
        audit = self.audit_json["audit"]
        self.assertGreater(audit["duplicate_rows_removed"], 0)
        self.assertGreater(audit["negative_or_invalid_rows_removed"], 0)
        self.assertTrue((self.sales["quantity"] > 0).all())
        self.assertTrue((self.sales["net_amount"] >= 0).all())
        self.assertEqual(int(self.sales["transaction_id"].nunique()), len(self.sales))

    def test_zero_sales_days_preserved_on_calendar_spine(self) -> None:
        self.assertEqual(len(self.dim_date), 365)
        self.assertEqual(len(self.daily), 365)
        zero_days = self.daily[self.daily["is_zero_sales_day"] == 1]
        self.assertEqual(len(zero_days), 4)
        self.assertTrue((zero_days["total_net_revenue"] == 0).all())
        # Baseline including zero-sales days must be strictly lower than non-zero-only baseline
        for _, row in self.uplift.iterrows():
            self.assertLess(row["baseline_avg_daily_rev"], row["baseline_avg_daily_rev_no_zero_days"])

    def test_overlapping_promotions_no_double_counting(self) -> None:
        overlap_days = self.daily[self.daily["is_overlap_day"] == 1]
        self.assertEqual(len(overlap_days), 8)
        # Sum of daily_performance net revenue must match sum of fact_sales net_amount exactly
        daily_total = round(float(self.daily["total_net_revenue"].sum()), 2)
        fact_total = round(float(self.sales["net_amount"].sum()), 2)
        self.assertAlmostEqual(daily_total, fact_total, places=2)

    def test_outlier_days_flagged_and_adjusted(self) -> None:
        outliers = self.daily[self.daily["is_outlier_day"] == 1]
        self.assertEqual(len(outliers), 3)
        # Cyber Week (PROMO_07) had 1 outlier day (2025-11-29); adjusted uplift should differ from raw
        p7 = self.uplift[self.uplift["promo_id"] == "PROMO_07"].iloc[0]
        self.assertEqual(int(p7["outlier_days_in_window"]), 1)
        self.assertLess(p7["uplift_excl_outliers_pct"], p7["uplift_vs_baseline_pct"])

    def test_all_eight_promotions_have_uplift_and_sql_parity(self) -> None:
        self.assertEqual(len(self.uplift), 8)
        self.assertFalse(self.uplift["uplift_vs_baseline_pct"].isna().any())
        self.assertFalse(self.uplift["uplift_vs_pre_pct"].isna().any())
        sql_total = self.conn.execute("SELECT ROUND(SUM(net_amount), 2) FROM fact_sales").fetchone()[0]
        self.assertAlmostEqual(float(sql_total), float(self.sales["net_amount"].sum()), places=2)


if __name__ == "__main__":
    unittest.main()
