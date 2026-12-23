# Executive Insights Summary

## 1. Overall Portfolio Performance (2025)
- **Total Clean Transactions:** `10,925` orders across `365` calendar days (`4` zero-sales days preserved).
- **Total Net Revenue:** `$1,596,507.64` (`$1,631,378.92` gross minus `$34,871.28` in promotional discounts).
- **Total Gross Margin:** `$894,622.04` (`56.04%` overall margin).

## 2. Top Findings from Before/After & Baseline Analysis

1. **Outlier Days Distort Both Promo and Baseline Benchmarks:**
   - Excluding the 3 statistical outlier days (`2025-06-12`, `2025-08-19`, `2025-11-29`) lowers `PROMO_07` (*Cyber Week Electronics*) uplift from `+242.63%` to `+178.47%` and `PROMO_08` (*Holiday Early Bird Bundle*) from `+120.67%` to `+94.34%`.
   - Simultaneously, removing the two non-promo outlier spikes (`2025-06-12` and `2025-08-19`) reveals higher true baseline-relative uplift for `PROMO_01` (`+93.50%` -> `+110.71%`), `PROMO_02` (`+138.94%` -> `+166.99%`), and `PROMO_04` (`+133.62%` -> `+158.81%`).

2. **Moderate Discounts Preserve Higher Incremental Margin Efficiency:**
   - `PROMO_02` (*Spring Tech Surge*, 20% off Electronics) generated `$29,805.16` incremental revenue and `$11,367.83` incremental gross margin (`+105.61%` margin uplift).
   - By contrast, `PROMO_07` (*Cyber Week Electronics*, 28% off Electronics) generated nearly identical incremental revenue (`$29,743.22`) at a steeper `$12,954.43` direct discount cost, yielding `$8,924.53` incremental margin — demonstrating diminishing margin returns beyond ~20% discounting in Electronics.

3. **Overlapping Campaigns Mask Signal in Naive Before/After Windows:**
   - `PROMO_03` (*Sitewide Payday Flash*, 12% off) overlapped with `PROMO_02` for 4 of its 6 days. Its naive before/after metric (`uplift_vs_pre_pct = +2.21%`) looked flat only because the prior 6 days were already lifted by `PROMO_02`. Against the steady-state non-promo baseline, `PROMO_03` delivered `+39.27%` uplift (`+11.07%` on non-overlapping days).

4. **Post-Promo Pull-Forward Hangover Detected in Sitewide & Apparel Sales:**
   - `PROMO_03` (`-24.14%` post vs pre) and `PROMO_08` (`-27.48%` post vs pre) showed measurable demand pull-forward dips immediately after campaign close, whereas `PROMO_06` (*Back to Routine Essentials*, Groceries, 10% off) sustained `+24.28%` post-promo retention.

5. **Calendar-Complete Baselines Prevent Phantom Lift Inflation:**
   - Omitting the 4 zero-sales days inflates the storewide non-promo baseline from `$4,140.50/day` to `$4,183.34/day` (`+$42.84/day`). Furthermore, `PROMO_05` (*Mid-Year Kitchen & Home Event*) suffered a gateway outage on `2025-07-13` yet still achieved `+111.25%` uplift across its full 12-day window.

## 3. Actionable Recommendations
- **Cap Electronics Discounts at 20%:** Test 18–20% caps instead of 28% during peak Q4 Cyber Week to protect `$2,400+` per campaign in gross margin dollars.
- **Stagger Sitewide Flash Sales Away from Category Surges:** Avoid overlapping `Sitewide Payday Flash` with `Spring Tech Surge` to isolate incremental traffic and prevent discount stacking.
- **Mandate Outlier-Adjusted Reporting:** Always report both raw and outlier-adjusted (`Q3 + 3*IQR`) uplift in executive QBRs.
