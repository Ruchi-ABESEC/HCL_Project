"""
Generate a realistic Retail & E-Commerce Sales & Promotions dataset (2025)
with deliberate data-quality issues (for ETL cleaning) and analytical edge cases:
  1. Overlapping promotions
  2. Zero-sales days (calendar gaps in transactions)
  3. Outlier days (extreme B2B / viral spikes)
"""

from __future__ import annotations

import os
from datetime import date, timedelta
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")


def build_products() -> pd.DataFrame:
    products = [
        # product_id, product_name, category, subcategory, unit_price, unit_cost
        ("P001", "AeroSound Wireless Headphones", "Electronics", "Audio", 149.99, 68.00),
        ("P002", "Lumina 4K Smart Monitor 27\"", "Electronics", "Displays", 329.00, 185.00),
        ("P003", "PulseFit Smartwatch Pro", "Electronics", "Wearables", 199.00, 92.00),
        ("P004", "VoltCharge GaN 65W Adapter", "Electronics", "Accessories", 45.00, 14.50),
        ("P005", "NordicWeave Merino Sweater", "Apparel", "Knitwear", 89.00, 31.00),
        ("P006", "StrideFlex Running Shoes", "Apparel", "Footwear", 124.00, 46.00),
        ("P007", "UrbanDenim Slim Jeans", "Apparel", "Bottoms", 74.00, 26.00),
        ("P008", "BreezeTech Linen Shirt", "Apparel", "Tops", 58.00, 19.00),
        ("P009", "BaristaPro Espresso Maker", "Home & Kitchen", "Appliances", 249.00, 118.00),
        ("P010", "ChefEdge 8-Piece Knife Set", "Home & Kitchen", "Cookware", 119.00, 42.00),
        ("P011", "CloudRest Bamboo Sheet Set", "Home & Kitchen", "Bedding", 95.00, 34.00),
        ("P012", "PureMist Air Purifier", "Home & Kitchen", "Appliances", 165.00, 79.00),
        ("P013", "GlowSerum Vitamin C Drops", "Beauty", "Skincare", 42.00, 10.50),
        ("P014", "VelvetMatte Lip Collection", "Beauty", "Cosmetics", 36.00, 9.00),
        ("P015", "BotaniCalm Night Cream", "Beauty", "Skincare", 54.00, 14.00),
        ("P016", "ArtisanRoast Whole Bean 1kg", "Groceries", "Beverages", 28.00, 11.00),
        ("P017", "ColdPress Extra Virgin Olive Oil", "Groceries", "Pantry", 24.00, 10.20),
        ("P018", "MatchaZen Ceremonial Tin", "Groceries", "Beverages", 34.00, 13.50),
    ]
    return pd.DataFrame(
        products,
        columns=[
            "product_id",
            "product_name",
            "category",
            "subcategory",
            "unit_price",
            "unit_cost",
        ],
    )


def build_promotions() -> pd.DataFrame:
    """
    Create 8 distinct promotions across 2025, including two intentional overlaps:
      - PROMO_02 (Spring Tech Surge: Mar 10 - Mar 23) overlaps with
        PROMO_03 (Sitewide Payday Flash: Mar 20 - Mar 25) on Mar 20 - Mar 23!
      - PROMO_06 (Cyber Week Electronics: Nov 24 - Dec 01) overlaps with
        PROMO_07 (Holiday Home & Apparel Early Bird: Nov 28 - Dec 07) on Nov 28 - Dec 01!
    """
    promos = [
        ("PROMO_01", "New Year Refresh Sale", "Percentage", 15.0, "Apparel", "2025-01-12", "2025-01-21", 2),
        ("PROMO_02", "Spring Tech Surge", "Percentage", 20.0, "Electronics", "2025-03-10", "2025-03-23", 1),
        ("PROMO_03", "Sitewide Payday Flash", "Percentage", 12.0, "All", "2025-03-20", "2025-03-25", 2),
        ("PROMO_04", "Summer Glow Beauty Week", "Percentage", 25.0, "Beauty", "2025-05-11", "2025-05-20", 1),
        ("PROMO_05", "Mid-Year Kitchen & Home Event", "Percentage", 18.0, "Home & Kitchen", "2025-07-07", "2025-07-18", 1),
        ("PROMO_06", "Back to Routine Essentials", "Percentage", 10.0, "Groceries", "2025-09-08", "2025-09-17", 1),
        ("PROMO_07", "Cyber Week Electronics", "Percentage", 28.0, "Electronics", "2025-11-24", "2025-12-01", 1),
        ("PROMO_08", "Holiday Early Bird Bundle", "Percentage", 15.0, "All", "2025-11-28", "2025-12-07", 2),
    ]
    return pd.DataFrame(
        promos,
        columns=[
            "promo_id",
            "promo_name",
            "promo_type",
            "discount_pct",
            "target_category",
            "start_date",
            "end_date",
            "priority_rank",
        ],
    )


def generate() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    rng = np.random.default_rng(202505)

    products_df = build_products()
    promos_df = build_promotions()

    # Deliberate zero-sales days (platform maintenance / warehouse stocktake)
    zero_sales_dates = {
        date(2025, 2, 16),   # Non-promo Sunday maintenance
        date(2025, 4, 27),   # Non-promo warehouse audit
        date(2025, 7, 13),   # Mid-promo payment gateway outage (PROMO_05)
        date(2025, 10, 19),  # Non-promo ERP upgrade
    }

    # Deliberate outlier days
    outlier_dates = {
        date(2025, 6, 12): ("B2B_BULK_NON_PROMO", 8.5),   # Corporate gifting bulk order on non-promo day
        date(2025, 11, 29): ("CYBER_VIRAL_SPIKE", 3.8),   # Massive Black Friday/Cyber weekend viral spike
        date(2025, 8, 19): ("FLASH_INFLUENCER", 6.0),     # Unplanned influencer mention on non-promo day
    }

    regions = ["North", "South", "East", "West"]
    region_weights = [0.28, 0.24, 0.26, 0.22]
    channels = ["Web", "Mobile App", "Marketplace"]
    channel_weights = [0.46, 0.38, 0.16]

    # Uplift multipliers per promo (realistic elasticity)
    promo_lift = {
        "PROMO_01": 1.32,
        "PROMO_02": 1.48,
        "PROMO_03": 1.28,
        "PROMO_04": 1.55,
        "PROMO_05": 1.40,
        "PROMO_06": 1.22,
        "PROMO_07": 1.75,
        "PROMO_08": 1.35,
    }

    start_dt = date(2025, 1, 1)
    end_dt = date(2025, 12, 31)

    rows = []
    txn_counter = 100001

    cur = start_dt
    while cur <= end_dt:
        if cur in zero_sales_dates:
            cur += timedelta(days=1)
            continue

        cur_str = cur.isoformat()
        dow = cur.weekday()  # 0=Mon, 6=Sun
        weekend_mult = 1.25 if dow in (4, 5, 6) else 1.0
        # Gentle seasonal curve (higher in Nov/Dec)
        month_mult = 1.0 + (0.28 if cur.month in (11, 12) else (0.08 if cur.month in (3, 7) else 0.0))

        # Active promos on this date
        active_promos = promos_df[
            (promos_df["start_date"] <= cur_str) & (promos_df["end_date"] >= cur_str)
        ].sort_values("priority_rank")

        base_orders = int(rng.poisson(24 * weekend_mult * month_mult))
        # Promotions drive incremental daily order traffic
        if len(active_promos) > 0:
            top_promo_id = str(active_promos.iloc[0]["promo_id"])
            traffic_lift = promo_lift.get(top_promo_id, 1.35)
            # Category promos add targeted lift; All-category promos lift overall traffic
            if active_promos.iloc[0]["target_category"] == "All":
                base_orders = int(base_orders * traffic_lift)
            else:
                base_orders = int(base_orders * (1.0 + (traffic_lift - 1.0) * 0.65))

        if cur in outlier_dates:
            _, mult = outlier_dates[cur]
            base_orders = int(base_orders * mult)

        for _ in range(max(base_orders, 1)):
            # During a category promotion, shoppers skew modestly toward the promoted category
            if len(active_promos) > 0 and active_promos.iloc[0]["target_category"] != "All" and rng.random() < 0.22:
                target_cat = active_promos.iloc[0]["target_category"]
                cat_prods = products_df[products_df["category"] == target_cat]
                prod = cat_prods.sample(1, random_state=int(rng.integers(0, 1_000_000))).iloc[0]
            else:
                prod = products_df.sample(1, random_state=int(rng.integers(0, 1_000_000))).iloc[0]
            cat = prod["category"]

            # Find matching active promotions for this product's category
            matching = active_promos[
                (active_promos["target_category"] == cat)
                | (active_promos["target_category"] == "All")
            ]

            # Baseline probability of buying vs promo-induced orders
            is_promo = 0
            primary_promo_id = ""
            secondary_promo_id = ""
            discount_pct = 0.0

            if len(matching) > 0:
                # Primary promo by lowest priority_rank
                primary = matching.iloc[0]
                lift = promo_lift[primary["promo_id"]]
                # Higher probability of promo conversion when lifted
                if rng.random() < min(0.88, 0.55 * lift / 1.4):
                    is_promo = 1
                    primary_promo_id = primary["promo_id"]
                    discount_pct = float(primary["discount_pct"])
                    if len(matching) > 1:
                        secondary_promo_id = str(matching.iloc[1]["promo_id"])
                        # Stacked or capped partial additional discount on overlap days
                        discount_pct = min(35.0, discount_pct + 5.0)
            else:
                # Small post-promo dip for 4 days after major Electronics/Home promos
                pass

            qty = int(rng.choice([1, 1, 1, 2, 2, 3], p=[0.48, 0.15, 0.12, 0.14, 0.06, 0.05]))
            if is_promo == 1 and rng.random() < 0.35:
                qty += 1
            if cur in outlier_dates and outlier_dates[cur][0] == "B2B_BULK_NON_PROMO":
                qty = int(rng.integers(3, 9))

            unit_price = float(prod["unit_price"])
            unit_cost = float(prod["unit_cost"])
            gross_amount = round(unit_price * qty, 2)
            discount_amount = round(gross_amount * (discount_pct / 100.0), 2)
            net_amount = round(gross_amount - discount_amount, 2)
            total_cost = round(unit_cost * qty, 2)

            region = str(rng.choice(regions, p=region_weights))
            channel = str(rng.choice(channels, p=channel_weights))
            cust_id = f"C{int(rng.integers(1001, 2800))}"

            rows.append(
                {
                    "transaction_id": f"TXN{txn_counter}",
                    "order_date": cur_str,
                    "customer_id": cust_id,
                    "product_id": prod["product_id"],
                    "region": region,
                    "channel": channel,
                    "quantity": qty,
                    "unit_price": unit_price,
                    "gross_amount": gross_amount,
                    "discount_flag": is_promo,
                    "promo_id": primary_promo_id if primary_promo_id else None,
                    "secondary_promo_id": secondary_promo_id if secondary_promo_id else None,
                    "discount_pct": discount_pct,
                    "discount_amount": discount_amount,
                    "net_amount": net_amount,
                    "total_cost": total_cost,
                }
            )
            txn_counter += 1

        cur += timedelta(days=1)

    sales_df = pd.DataFrame(rows)

    # Inject controlled data-quality anomalies into raw_sales_transactions.csv
    # so the ETL pipeline demonstrates real cleaning & auditing:
    # 1. 18 exact duplicate rows
    dups = sales_df.sample(18, random_state=42)
    # 2. 12 rows with negative quantity (cancelled/corrupt POS lines)
    neg_idx = sales_df.sample(12, random_state=7).index
    sales_df.loc[neg_idx, "quantity"] = -sales_df.loc[neg_idx, "quantity"]
    sales_df.loc[neg_idx, "net_amount"] = -sales_df.loc[neg_idx, "net_amount"]
    # 3. 10 rows with missing region (nulls)
    null_reg_idx = sales_df.sample(10, random_state=99).index
    sales_df.loc[null_reg_idx, "region"] = None
    # 4. 8 rows with alternative slash date format (DD/MM/YYYY) to test date standardization
    slash_idx = sales_df.sample(8, random_state=123).index
    sales_df.loc[slash_idx, "order_date"] = pd.to_datetime(
        sales_df.loc[slash_idx, "order_date"]
    ).dt.strftime("%d/%m/%Y")
    # 5. 6 rows with discount_flag=1 but missing promo_id / zero discount (inconsistent flag)
    bad_flag_idx = sales_df[sales_df["discount_flag"] == 0].sample(6, random_state=55).index
    sales_df.loc[bad_flag_idx, "discount_flag"] = 1
    sales_df.loc[bad_flag_idx, "promo_id"] = None
    sales_df.loc[bad_flag_idx, "discount_pct"] = 0.0

    raw_sales = pd.concat([sales_df, dups], ignore_index=True)

    products_df.to_csv(os.path.join(RAW_DIR, "raw_products.csv"), index=False)
    promos_df.to_csv(os.path.join(RAW_DIR, "raw_promotions.csv"), index=False)
    raw_sales.to_csv(os.path.join(RAW_DIR, "raw_sales_transactions.csv"), index=False)

    print(f"Generated raw_products.csv: {len(products_df)} rows")
    print(f"Generated raw_promotions.csv: {len(promos_df)} rows")
    print(f"Generated raw_sales_transactions.csv: {len(raw_sales)} rows")


if __name__ == "__main__":
    generate()
