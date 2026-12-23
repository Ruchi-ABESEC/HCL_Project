// =============================================================================
// Project 5: Discount and Promotion Impact Analysis
// Power Query M Script: Load & Clean Sales Transactions
// =============================================================================
let
    Source = Csv.Document(
        File.Contents("data/processed/clean_sales_transactions.csv"),
        [Delimiter=",", Columns=19, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"transaction_id", type text},
        {"order_date", type date},
        {"customer_id", type text},
        {"product_id", type text},
        {"region", type text},
        {"channel", type text},
        {"quantity", Int64.Type},
        {"unit_price", Currency.Type},
        {"gross_amount", Currency.Type},
        {"discount_flag", Int64.Type},
        {"promo_id", type text},
        {"secondary_promo_id", type text},
        {"discount_pct", type number},
        {"discount_amount", Currency.Type},
        {"net_amount", Currency.Type},
        {"total_cost", Currency.Type},
        {"category", type text},
        {"subcategory", type text},
        {"gross_margin", Currency.Type}
    })
in
    ChangedTypes
