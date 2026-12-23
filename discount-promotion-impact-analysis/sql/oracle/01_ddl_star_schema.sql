-- =============================================================================
-- Project 5: Discount and Promotion Impact Analysis
-- Oracle SQL DDL: Star Schema (Dimensions + Fact + Bridge/Audit)
-- Target Platform: Oracle Database 19c / 21c
-- =============================================================================

-- 1. Calendar Dimension (365-day spine to preserve zero-sales days)
CREATE TABLE DIM_DATE (
    DATE_KEY                 NUMBER(8)     PRIMARY KEY,
    ORDER_DATE               DATE          NOT NULL UNIQUE,
    YEAR_NUM                 NUMBER(4)     NOT NULL,
    QUARTER_LABEL            VARCHAR2(4)   NOT NULL,
    MONTH_NUM                NUMBER(2)     NOT NULL,
    MONTH_NAME               VARCHAR2(10)  NOT NULL,
    WEEK_OF_YEAR             NUMBER(2)     NOT NULL,
    DAY_OF_WEEK              NUMBER(1)     NOT NULL,
    DAY_NAME                 VARCHAR2(10)  NOT NULL,
    IS_WEEKEND               NUMBER(1)     DEFAULT 0 CHECK (IS_WEEKEND IN (0, 1)),
    ACTIVE_PROMO_COUNT       NUMBER(2)     DEFAULT 0 NOT NULL,
    ACTIVE_PROMO_IDS         VARCHAR2(100),
    PRIMARY_CALENDAR_PROMO   VARCHAR2(20),
    IS_PROMO_CALENDAR_DAY    NUMBER(1)     DEFAULT 0 CHECK (IS_PROMO_CALENDAR_DAY IN (0, 1)),
    IS_OVERLAP_DAY           NUMBER(1)     DEFAULT 0 CHECK (IS_OVERLAP_DAY IN (0, 1))
);

-- 2. Product Dimension
CREATE TABLE DIM_PRODUCT (
    PRODUCT_ID               VARCHAR2(20)  PRIMARY KEY,
    PRODUCT_NAME             VARCHAR2(150) NOT NULL,
    CATEGORY                 VARCHAR2(60)  NOT NULL,
    SUBCATEGORY              VARCHAR2(60)  NOT NULL,
    UNIT_PRICE               NUMBER(12, 2) NOT NULL CHECK (UNIT_PRICE >= 0),
    UNIT_COST                NUMBER(12, 2) NOT NULL CHECK (UNIT_COST >= 0)
);

-- 3. Promotion Dimension
CREATE TABLE DIM_PROMOTION (
    PROMO_ID                 VARCHAR2(20)  PRIMARY KEY,
    PROMO_NAME               VARCHAR2(150) NOT NULL,
    PROMO_TYPE               VARCHAR2(30)  NOT NULL,
    DISCOUNT_PCT             NUMBER(5, 2)  NOT NULL CHECK (DISCOUNT_PCT BETWEEN 0 AND 100),
    TARGET_CATEGORY          VARCHAR2(60)  NOT NULL,
    START_DATE               DATE          NOT NULL,
    END_DATE                 DATE          NOT NULL,
    PRIORITY_RANK            NUMBER(3)     DEFAULT 1 NOT NULL,
    CONSTRAINT CHK_PROMO_DATES CHECK (END_DATE >= START_DATE)
);

-- 4. Sales Fact Table (Transaction Line Grain)
CREATE TABLE FACT_SALES (
    TRANSACTION_ID           VARCHAR2(30)  PRIMARY KEY,
    DATE_KEY                 NUMBER(8)     NOT NULL,
    ORDER_DATE               DATE          NOT NULL,
    CUSTOMER_ID              VARCHAR2(20)  NOT NULL,
    PRODUCT_ID               VARCHAR2(20)  NOT NULL,
    REGION                   VARCHAR2(40)  DEFAULT 'Unknown' NOT NULL,
    CHANNEL                  VARCHAR2(40)  NOT NULL,
    QUANTITY                 NUMBER(10)    NOT NULL CHECK (QUANTITY > 0),
    UNIT_PRICE               NUMBER(12, 2) NOT NULL,
    GROSS_AMOUNT             NUMBER(14, 2) NOT NULL,
    DISCOUNT_FLAG            NUMBER(1)     DEFAULT 0 CHECK (DISCOUNT_FLAG IN (0, 1)),
    PROMO_ID                 VARCHAR2(20),
    SECONDARY_PROMO_ID       VARCHAR2(20),
    DISCOUNT_PCT             NUMBER(5, 2)  DEFAULT 0 NOT NULL,
    DISCOUNT_AMOUNT          NUMBER(14, 2) DEFAULT 0 NOT NULL,
    NET_AMOUNT               NUMBER(14, 2) NOT NULL CHECK (NET_AMOUNT >= 0),
    TOTAL_COST               NUMBER(14, 2) NOT NULL,
    GROSS_MARGIN             NUMBER(14, 2) NOT NULL,
    CONSTRAINT FK_FACT_DATE     FOREIGN KEY (ORDER_DATE) REFERENCES DIM_DATE(ORDER_DATE),
    CONSTRAINT FK_FACT_PRODUCT  FOREIGN KEY (PRODUCT_ID) REFERENCES DIM_PRODUCT(PRODUCT_ID),
    CONSTRAINT FK_FACT_PROMO    FOREIGN KEY (PROMO_ID)   REFERENCES DIM_PROMOTION(PROMO_ID)
);

-- 5. Performance Indexes
CREATE INDEX IDX_FACT_SALES_DATE     ON FACT_SALES (ORDER_DATE);
CREATE INDEX IDX_FACT_SALES_PROMO    ON FACT_SALES (PROMO_ID, DISCOUNT_FLAG);
CREATE INDEX IDX_FACT_SALES_PRODUCT  ON FACT_SALES (PRODUCT_ID);
CREATE INDEX IDX_FACT_SALES_REGION   ON FACT_SALES (REGION, CHANNEL);
