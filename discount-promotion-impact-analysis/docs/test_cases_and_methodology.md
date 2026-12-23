# Methodology & Edge-Case Handling

## 1. Before / After & Baseline Comparison Methodology
1. **Equal-Length Pre/Post Windows:** For a promotion of length $D$ days (`[start_date, end_date]`), the **Before** window is `[start_date - D, start_date - 1]` and the **After** window is `[end_date + 1, end_date + D]`.
2. **Category-Scoped Comparison:** Category-specific promotions (e.g., `PROMO_02` targeting `Electronics`) compare `Electronics` promo-window revenue against `Electronics` pre/post/baseline revenue. Sitewide promotions (`target_category = 'All'`) compare total store revenue.
3. **Calendar-Complete Non-Promo Baseline:** Average daily metrics across all calendar days in 2025 where `is_promo_calendar_day = 0`.

## 2. Key Test Cases

### Test Case 1: Overlapping Promotions (`8` calendar days)
- **Where it occurs:**
  - `2025-03-20` to `2025-03-23`: `PROMO_02` (*Spring Tech Surge*, 20% off Electronics) overlaps `PROMO_03` (*Sitewide Payday Flash*, 12% off All).
  - `2025-11-28` to `2025-12-01`: `PROMO_07` (*Cyber Week Electronics*, 28% off Electronics) overlaps `PROMO_08` (*Holiday Early Bird Bundle*, 15% off All).
- **Risk:** Summing promo-attributed sales without deduplication double-counts overlap days; comparing `PROMO_03` only to its pre-promo window (`2025-03-14` to `2025-03-19`) compares against `PROMO_02`!
- **Solution:**
  - Priority-rank assignment (`promo_id` = primary, `secondary_promo_id` = stacked) guarantees `SUM(net_amount)` never double-counts.
  - Both `uplift_vs_baseline_pct` (`+39.27%` for `PROMO_03`) and `uplift_excl_overlaps_pct` (`+11.07%` for `PROMO_03`) are reported alongside `uplift_vs_pre_pct` (`+2.21%`).

### Test Case 2: Zero-Sales Days (`4` calendar days)
- **Where it occurs:** `2025-02-16`, `2025-04-27`, `2025-07-13` (inside `PROMO_05`!), and `2025-10-19`.
- **Risk:** Computing `AVG(daily_revenue)` directly on `FACT_SALES` drops zero-sales days, artificially inflating the non-promo baseline (e.g., storewide baseline rises from `$4,140.50` to `$4,183.34`).
- **Solution:** `DIM_DATE` calendar spine left join preserves `$0.00` rows in `daily_performance.csv` and `V_DAILY_BASELINE`.

### Test Case 3: Outlier Days (`3` statistical spike days)
- **Where it occurs:**
  - `2025-06-12`: `$99,021.47` (`z = 17.443`, Non-promo B2B bulk order)
  - `2025-08-19`: `$24,921.89` (`z = 3.780`, Non-promo viral influencer spike)
  - `2025-11-29`: `$25,901.56` (`z = 3.960`, `PROMO_07` + `PROMO_08` Cyber spike)
- **Risk:** Non-promo spikes inflate the baseline and suppress apparent uplift for regular campaigns (`PROMO_01`–`PROMO_06`), while `2025-11-29` exaggerates `PROMO_07` (`+242.63%` raw vs `+178.47%` outlier-adjusted) and `PROMO_08` (`+120.67%` raw vs `+94.34%` outlier-adjusted).
- **Solution:** Tukey upper fence (`Q3 + 3.0 * IQR = $10,130.87`) and `z > 3.0` flag `is_outlier_day = 1` and compute `uplift_excl_outliers_pct`.
