# Star-Schema Architecture & Entity Relationships

The warehouse model follows a Kimball star schema centered on `FACT_SALES` at the **transaction line grain**, anchored to a complete 365-day calendar spine (`DIM_DATE`).

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_SALES : "ORDER_DATE (0..N, preserves zero-sales days)"
    DIM_PRODUCT ||--o{ FACT_SALES : "PRODUCT_ID (1..N)"
    DIM_PROMOTION ||--o{ FACT_SALES : "PROMO_ID primary attribution (0..N)"
    DIM_DATE ||--|| DAILY_PERFORMANCE : "ORDER_DATE (1..1)"
    DIM_PROMOTION ||--|| PROMO_UPLIFT_SUMMARY : "PROMO_ID (1..1)"

    DIM_DATE {
        int date_key PK
        date order_date UK
        int year
        string quarter
        int month_num
        string month_name
        int active_promo_count
        string active_promo_ids
        int is_promo_calendar_day
        int is_overlap_day
    }

    DIM_PRODUCT {
        string product_id PK
        string product_name
        string category
        string subcategory
        decimal unit_price
        decimal unit_cost
    }

    DIM_PROMOTION {
        string promo_id PK
        string promo_name
        string promo_type
        decimal discount_pct
        string target_category
        date start_date
        date end_date
        int priority_rank
    }

    FACT_SALES {
        string transaction_id PK
        date order_date FK
        string customer_id
        string product_id FK
        string region
        string channel
        int quantity
        decimal gross_amount
        int discount_flag
        string promo_id FK
        string secondary_promo_id
        decimal discount_pct
        decimal discount_amount
        decimal net_amount
        decimal total_cost
        decimal gross_margin
    }
```

## Grain & Attribution Rules
- **Fact Grain:** One row per cleaned order line (`transaction_id`), totaling **10,925** clean rows (`$1,596,507.64` net revenue).
- **Zero-Sales Preservation:** `DIM_DATE` holds all **365** days of 2025. Left-joining `FACT_SALES` onto `DIM_DATE` ensures the 4 zero-sales days remain `$0.00` in daily baseline calculations.
- **No Double Counting on Overlaps:** Each discounted transaction maps to a single primary `promo_id` chosen by `priority_rank`, while `secondary_promo_id` preserves stacked campaign visibility.
