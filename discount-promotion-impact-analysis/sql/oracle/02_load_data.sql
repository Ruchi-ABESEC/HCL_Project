-- =============================================================================
-- Project 5: Discount and Promotion Impact Analysis
-- Oracle SQL Staging & Idempotent MERGE Load Script
-- =============================================================================
-- Prerequisite: Load processed CSVs into STG_FACT_SALES / DIM_* via SQL*Loader
-- or Oracle External Tables. Below is the idempotent MERGE pattern used after
-- Python ETL (python/etl_and_uplift_analysis.py) cleans raw anomalies.

/*
Example SQL*Loader command for cleaned transactions:
  sqlldr userid=retail_dw/password@ORCL control=load_fact_sales.ctl log=load_fact_sales.log
*/

CREATE TABLE STG_FACT_SALES (
    TRANSACTION_ID     VARCHAR2(30),
    ORDER_DATE         VARCHAR2(20),
    CUSTOMER_ID        VARCHAR2(20),
    PRODUCT_ID         VARCHAR2(20),
    REGION             VARCHAR2(40),
    CHANNEL            VARCHAR2(40),
    QUANTITY           NUMBER(10),
    UNIT_PRICE         NUMBER(12, 2),
    GROSS_AMOUNT       NUMBER(14, 2),
    DISCOUNT_FLAG      NUMBER(1),
    PROMO_ID           VARCHAR2(20),
    SECONDARY_PROMO_ID VARCHAR2(20),
    DISCOUNT_PCT       NUMBER(5, 2),
    DISCOUNT_AMOUNT    NUMBER(14, 2),
    NET_AMOUNT         NUMBER(14, 2),
    TOTAL_COST         NUMBER(14, 2),
    GROSS_MARGIN       NUMBER(14, 2)
);

MERGE INTO FACT_SALES tgt
USING (
    SELECT
        TRIM(TRANSACTION_ID) AS TRANSACTION_ID,
        TO_NUMBER(TO_CHAR(TO_DATE(ORDER_DATE, 'YYYY-MM-DD'), 'YYYYMMDD')) AS DATE_KEY,
        TO_DATE(ORDER_DATE, 'YYYY-MM-DD') AS ORDER_DATE,
        CUSTOMER_ID,
        PRODUCT_ID,
        NVL(REGION, 'Unknown') AS REGION,
        CHANNEL,
        QUANTITY,
        UNIT_PRICE,
        GROSS_AMOUNT,
        CASE WHEN PROMO_ID IS NULL AND NVL(DISCOUNT_PCT, 0) = 0 THEN 0 ELSE DISCOUNT_FLAG END AS DISCOUNT_FLAG,
        NULLIF(TRIM(PROMO_ID), '') AS PROMO_ID,
        NULLIF(TRIM(SECONDARY_PROMO_ID), '') AS SECONDARY_PROMO_ID,
        NVL(DISCOUNT_PCT, 0) AS DISCOUNT_PCT,
        NVL(DISCOUNT_AMOUNT, 0) AS DISCOUNT_AMOUNT,
        NET_AMOUNT,
        TOTAL_COST,
        GROSS_MARGIN
    FROM STG_FACT_SALES
    WHERE QUANTITY > 0
      AND NET_AMOUNT >= 0
) src
ON (tgt.TRANSACTION_ID = src.TRANSACTION_ID)
WHEN MATCHED THEN UPDATE SET
    tgt.REGION          = src.REGION,
    tgt.DISCOUNT_FLAG   = src.DISCOUNT_FLAG,
    tgt.PROMO_ID        = src.PROMO_ID,
    tgt.NET_AMOUNT      = src.NET_AMOUNT,
    tgt.GROSS_MARGIN    = src.GROSS_MARGIN
WHEN NOT MATCHED THEN INSERT (
    TRANSACTION_ID, DATE_KEY, ORDER_DATE, CUSTOMER_ID, PRODUCT_ID,
    REGION, CHANNEL, QUANTITY, UNIT_PRICE, GROSS_AMOUNT,
    DISCOUNT_FLAG, PROMO_ID, SECONDARY_PROMO_ID, DISCOUNT_PCT,
    DISCOUNT_AMOUNT, NET_AMOUNT, TOTAL_COST, GROSS_MARGIN
) VALUES (
    src.TRANSACTION_ID, src.DATE_KEY, src.ORDER_DATE, src.CUSTOMER_ID, src.PRODUCT_ID,
    src.REGION, src.CHANNEL, src.QUANTITY, src.UNIT_PRICE, src.GROSS_AMOUNT,
    src.DISCOUNT_FLAG, src.PROMO_ID, src.SECONDARY_PROMO_ID, src.DISCOUNT_PCT,
    src.DISCOUNT_AMOUNT, src.NET_AMOUNT, src.TOTAL_COST, src.GROSS_MARGIN
);

COMMIT;
