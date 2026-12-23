"""
Interactive Localhost Web Dashboard & JSON API Server
for Project 5: Discount and Promotion Impact Analysis.

Uses Python standard library (http.server + sqlite3) so it runs cleanly
with zero extra web-framework dependencies.
"""

from __future__ import annotations

import json
import mimetypes
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "app", "static")
DB_PATH = os.path.join(BASE_DIR, "data", "processed", "retail_promo.db")
AUDIT_PATH = os.path.join(BASE_DIR, "data", "processed", "audit_metrics.json")
SQL_QUERY_PATH = os.path.join(BASE_DIR, "sql", "oracle", "03_conditional_aggregation.sql")
DAX_PATH = os.path.join(BASE_DIR, "powerbi", "dax_measures.dax")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def build_where_clause(params: dict[str, list[str]]) -> tuple[str, list[Any]]:
    clauses = ["1=1"]
    args: list[Any] = []
    cat = params.get("category", ["All"])[0]
    reg = params.get("region", ["All"])[0]
    chn = params.get("channel", ["All"])[0]
    if cat and cat != "All":
        clauses.append("f.category = ?")
        args.append(cat)
    if reg and reg != "All":
        clauses.append("f.region = ?")
        args.append(reg)
    if chn and chn != "All":
        clauses.append("f.channel = ?")
        args.append(chn)
    return " AND ".join(clauses), args


def get_overview_payload(params: dict[str, list[str]]) -> dict[str, Any]:
    exclude_outliers = params.get("exclude_outliers", ["0"])[0] == "1"
    exclude_overlaps = params.get("exclude_overlaps", ["0"])[0] == "1"
    where_sql, args = build_where_clause(params)

    conn = get_db()
    try:
        # Outlier & overlap date filters from daily_performance / dim_date
        day_filters = ["1=1"]
        if exclude_outliers:
            day_filters.append("dp.is_outlier_day = 0")
        if exclude_overlaps:
            day_filters.append("d.is_overlap_day = 0")
        day_filter_sql = " AND ".join(day_filters)

        # 1. Daily series left-joined on dim_date so zero-sales days remain visible
        daily_sql = f"""
        SELECT
            d.order_date,
            d.month_num,
            d.month_name,
            d.is_promo_calendar_day,
            d.is_overlap_day,
            d.active_promo_ids,
            dp.is_outlier_day,
            dp.z_score,
            COUNT(f.transaction_id) AS order_count,
            COALESCE(SUM(f.quantity), 0) AS total_units,
            ROUND(COALESCE(SUM(f.net_amount), 0), 2) AS net_revenue,
            ROUND(COALESCE(SUM(f.gross_margin), 0), 2) AS gross_margin,
            ROUND(COALESCE(SUM(f.discount_amount), 0), 2) AS discount_amount,
            ROUND(COALESCE(SUM(CASE WHEN f.discount_flag = 1 THEN f.net_amount ELSE 0 END), 0), 2) AS promo_revenue,
            ROUND(COALESCE(SUM(CASE WHEN f.discount_flag = 0 THEN f.net_amount ELSE 0 END), 0), 2) AS non_promo_revenue
        FROM dim_date d
        JOIN daily_performance dp ON d.order_date = dp.order_date
        LEFT JOIN fact_sales f ON d.order_date = f.order_date AND {where_sql}
        WHERE {day_filter_sql}
        GROUP BY d.order_date
        ORDER BY d.order_date
        """
        daily_rows = [dict(r) for r in conn.execute(daily_sql, args).fetchall()]
        for r in daily_rows:
            r["is_zero_sales_day"] = 1 if r["order_count"] == 0 else 0

        # 2. Aggregate KPIs from the filtered daily series
        total_net_rev = round(sum(r["net_revenue"] for r in daily_rows), 2)
        total_margin = round(sum(r["gross_margin"] for r in daily_rows), 2)
        total_discount = round(sum(r["discount_amount"] for r in daily_rows), 2)
        total_orders = sum(r["order_count"] for r in daily_rows)
        total_units = sum(r["total_units"] for r in daily_rows)
        promo_rev_txns = round(sum(r["promo_revenue"] for r in daily_rows), 2)

        promo_days = [r for r in daily_rows if r["is_promo_calendar_day"] == 1]
        base_days = [r for r in daily_rows if r["is_promo_calendar_day"] == 0]

        promo_avg_daily = round(sum(r["net_revenue"] for r in promo_days) / len(promo_days), 2) if promo_days else 0.0
        base_avg_daily = round(sum(r["net_revenue"] for r in base_days) / len(base_days), 2) if base_days else 0.0
        overall_uplift_pct = round(((promo_avg_daily - base_avg_daily) / base_avg_daily * 100.0), 2) if base_avg_daily else 0.0

        # 3. Category conditional aggregation (respecting region/channel + day filters)
        cat_filters = ["1=1"]
        cat_args: list[Any] = []
        reg = params.get("region", ["All"])[0]
        chn = params.get("channel", ["All"])[0]
        cat_sel = params.get("category", ["All"])[0]
        if reg != "All":
            cat_filters.append("f.region = ?")
            cat_args.append(reg)
        if chn != "All":
            cat_filters.append("f.channel = ?")
            cat_args.append(chn)
        if cat_sel != "All":
            cat_filters.append("f.category = ?")
            cat_args.append(cat_sel)
        if exclude_outliers:
            cat_filters.append("dp.is_outlier_day = 0")
        if exclude_overlaps:
            cat_filters.append("d.is_overlap_day = 0")

        cat_sql = f"""
        SELECT
            f.category,
            COUNT(*) AS total_orders,
            SUM(CASE WHEN f.discount_flag = 1 THEN 1 ELSE 0 END) AS promo_orders,
            SUM(CASE WHEN f.discount_flag = 0 THEN 1 ELSE 0 END) AS non_promo_orders,
            ROUND(SUM(CASE WHEN f.discount_flag = 1 THEN f.net_amount ELSE 0 END), 2) AS promo_revenue,
            ROUND(SUM(CASE WHEN f.discount_flag = 0 THEN f.net_amount ELSE 0 END), 2) AS non_promo_revenue,
            ROUND(SUM(f.net_amount), 2) AS total_revenue,
            ROUND(SUM(f.gross_margin), 2) AS total_margin,
            ROUND(AVG(CASE WHEN f.discount_flag = 1 THEN f.gross_margin * 100.0 / NULLIF(f.net_amount, 0) END), 2) AS promo_margin_pct,
            ROUND(AVG(CASE WHEN f.discount_flag = 0 THEN f.gross_margin * 100.0 / NULLIF(f.net_amount, 0) END), 2) AS non_promo_margin_pct
        FROM fact_sales f
        JOIN dim_date d ON f.order_date = d.order_date
        JOIN daily_performance dp ON f.order_date = dp.order_date
        WHERE {" AND ".join(cat_filters)}
        GROUP BY f.category
        ORDER BY total_revenue DESC
        """
        categories = [dict(r) for r in conn.execute(cat_sql, cat_args).fetchall()]

        # 4. Monthly aggregation
        monthly_map: dict[int, dict[str, Any]] = {}
        for r in daily_rows:
            m = r["month_num"]
            if m not in monthly_map:
                monthly_map[m] = {
                    "month_num": m,
                    "month_name": r["month_name"],
                    "promo_revenue": 0.0,
                    "non_promo_revenue": 0.0,
                    "net_revenue": 0.0,
                    "gross_margin": 0.0,
                    "orders": 0,
                }
            monthly_map[m]["promo_revenue"] += r["promo_revenue"]
            monthly_map[m]["non_promo_revenue"] += r["non_promo_revenue"]
            monthly_map[m]["net_revenue"] += r["net_revenue"]
            monthly_map[m]["gross_margin"] += r["gross_margin"]
            monthly_map[m]["orders"] += r["order_count"]

        monthly = []
        for m in sorted(monthly_map):
            row = monthly_map[m]
            for k in ("promo_revenue", "non_promo_revenue", "net_revenue", "gross_margin"):
                row[k] = round(row[k], 2)
            monthly.append(row)

        return {
            "kpis": {
                "total_net_revenue": total_net_rev,
                "total_gross_margin": total_margin,
                "gross_margin_pct": round((total_margin / total_net_rev * 100.0), 2) if total_net_rev else 0.0,
                "total_discount_cost": total_discount,
                "promo_revenue_share_pct": round((promo_rev_txns / total_net_rev * 100.0), 2) if total_net_rev else 0.0,
                "total_orders": total_orders,
                "total_units": total_units,
                "promo_avg_daily_revenue": promo_avg_daily,
                "baseline_avg_daily_revenue": base_avg_daily,
                "overall_uplift_pct": overall_uplift_pct,
                "active_days": len(daily_rows),
                "zero_sales_days": sum(1 for r in daily_rows if r["is_zero_sales_day"] == 1),
            },
            "daily": daily_rows,
            "categories": categories,
            "monthly": monthly,
        }
    finally:
        conn.close()


def get_promotions_payload() -> dict[str, Any]:
    conn = get_db()
    try:
        rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM promo_uplift_summary ORDER BY start_date").fetchall()
        ]
        return {"promotions": rows}
    finally:
        conn.close()


def get_promotion_detail(promo_id: str) -> dict[str, Any] | None:
    conn = get_db()
    try:
        promo = conn.execute(
            "SELECT * FROM promo_uplift_summary WHERE promo_id = ?", (promo_id,)
        ).fetchone()
        if not promo:
            return None
        p = dict(promo)
        cat = p["target_category"]
        dur = int(p["duration_days"])

        cat_join = "" if cat == "All" else "AND f.category = ?"
        query_args: list[Any] = [p["start_date"], dur, p["end_date"], dur]
        if cat != "All":
            query_args.insert(0, cat)

        # Fetch pre-promo + promo + post-promo daily trajectory
        traj_sql = f"""
        SELECT
            d.order_date,
            d.is_overlap_day,
            dp.is_outlier_day,
            CASE
                WHEN d.order_date < ? THEN 'Before'
                WHEN d.order_date > ? THEN 'After'
                ELSE 'Promo'
            END AS period_phase,
            COUNT(f.transaction_id) AS orders,
            COALESCE(SUM(f.quantity), 0) AS units,
            ROUND(COALESCE(SUM(f.net_amount), 0), 2) AS net_revenue,
            ROUND(COALESCE(SUM(f.gross_margin), 0), 2) AS gross_margin
        FROM dim_date d
        JOIN daily_performance dp ON d.order_date = dp.order_date
        LEFT JOIN fact_sales f
               ON d.order_date = f.order_date
              {cat_join}
        WHERE d.order_date BETWEEN date(?, '-' || ? || ' days') AND date(?, '+' || ? || ' days')
        GROUP BY d.order_date
        ORDER BY d.order_date
        """
        if cat == "All":
            traj_args = [
                p["start_date"], p["end_date"],
                p["start_date"], dur, p["end_date"], dur
            ]
        else:
            traj_args = [
                p["start_date"], p["end_date"],
                cat,
                p["start_date"], dur, p["end_date"], dur
            ]
        trajectory = [dict(r) for r in conn.execute(traj_sql, traj_args).fetchall()]

        # Product drill-down inside this promo window
        prod_cat_filter = "" if cat == "All" else "AND f.category = ?"
        prod_args: list[Any] = [p["start_date"], p["end_date"]]
        if cat != "All":
            prod_args.append(cat)

        prod_sql = f"""
        SELECT
            pr.product_id,
            pr.product_name,
            pr.category,
            pr.subcategory,
            COUNT(f.transaction_id) AS orders,
            SUM(f.quantity) AS units,
            ROUND(SUM(f.net_amount), 2) AS net_revenue,
            ROUND(SUM(f.discount_amount), 2) AS discount_cost,
            ROUND(SUM(f.gross_margin), 2) AS gross_margin
        FROM fact_sales f
        JOIN dim_product pr ON f.product_id = pr.product_id
        WHERE f.order_date BETWEEN ? AND ?
          {prod_cat_filter}
        GROUP BY pr.product_id
        ORDER BY net_revenue DESC
        """
        products = [dict(r) for r in conn.execute(prod_sql, prod_args).fetchall()]
        return {"promotion": p, "trajectory": trajectory, "products": products}
    finally:
        conn.close()


def get_edge_cases_payload() -> dict[str, Any]:
    with open(AUDIT_PATH, encoding="utf-8") as f:
        audit_data = json.load(f)

    conn = get_db()
    try:
        zero_days = [
            dict(r)
            for r in conn.execute(
                """
                SELECT order_date, day_name, month_name, is_promo_calendar_day, active_promo_ids, total_net_revenue
                FROM daily_performance
                WHERE is_zero_sales_day = 1
                ORDER BY order_date
                """
            ).fetchall()
        ]
        overlap_days = [
            dict(r)
            for r in conn.execute(
                """
                SELECT order_date, day_name, active_promo_count, active_promo_ids,
                       order_count, ROUND(total_net_revenue, 2) AS total_net_revenue,
                       ROUND(total_discount_amount, 2) AS total_discount_amount
                FROM daily_performance
                WHERE is_overlap_day = 1
                ORDER BY order_date
                """
            ).fetchall()
        ]
        outlier_days = [
            dict(r)
            for r in conn.execute(
                """
                SELECT order_date, day_name, is_promo_calendar_day, active_promo_ids,
                       order_count, total_units, ROUND(total_net_revenue, 2) AS total_net_revenue,
                       z_score
                FROM daily_performance
                WHERE is_outlier_day = 1
                ORDER BY total_net_revenue DESC
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    with open(SQL_QUERY_PATH, encoding="utf-8") as f:
        oracle_sql_text = f.read()
    with open(DAX_PATH, encoding="utf-8") as f:
        dax_text = f.read()

    return {
        "audit": audit_data["audit"],
        "edge_summary": audit_data["edge_cases"],
        "zero_days": zero_days,
        "overlap_days": overlap_days,
        "outlier_days": outlier_days,
        "oracle_sql": oracle_sql_text,
        "dax_measures": dax_text,
    }


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise server logs
        print(f"[Dashboard] {self.address_string()} - {format % args}")

    def send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_static(self, rel_path: str) -> None:
        safe_rel = rel_path.lstrip("/") or "index.html"
        full_path = os.path.normpath(os.path.join(STATIC_DIR, safe_rel))
        if not full_path.startswith(STATIC_DIR) or not os.path.isfile(full_path):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not Found")
            return
        mime, _ = mimetypes.guess_type(full_path)
        with open(full_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/api/health":
            self.send_json({"status": "ok", "project": "Discount and Promotion Impact Analysis"})
        elif path == "/api/overview":
            self.send_json(get_overview_payload(params))
        elif path == "/api/promotions":
            self.send_json(get_promotions_payload())
        elif path.startswith("/api/promotion/"):
            promo_id = path.split("/api/promotion/")[-1].strip("/")
            detail = get_promotion_detail(promo_id)
            if detail is None:
                self.send_json({"error": "Promotion not found"}, status=404)
            else:
                self.send_json(detail)
        elif path == "/api/edge-cases":
            self.send_json(get_edge_cases_payload())
        else:
            self.send_static("index.html" if path == "/" else path)


def run_server() -> None:
    port = int(os.environ.get("PORT", "8505"))
    server = ThreadingHTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"Discount & Promotion Impact Dashboard running at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    run_server()
