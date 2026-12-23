# Problem Statement & KPI Definitions

## 1. Business Problem
Retail and e-commerce teams routinely run seasonal, category-targeted, and sitewide promotions, yet often evaluate success using raw total revenue alone. Raw revenue overstates impact when:
- **Overlapping campaigns** double-count orders on shared promo dates.
- **Zero-sales days** (site outages, inventory freezes) are omitted from transaction-only averages, inflating baseline daily sales.
- **Outlier days** (one-off B2B bulk orders or viral spikes) distort either the promo average or the non-promo baseline.
- **Deep discounts** grow unit volume and top-line sales while eroding gross margin dollars.

**Objective:** Quantify true promotion uplift per campaign in Python, Oracle SQL, and an interactive BI dashboard by comparing promotional windows against matched pre/post windows and a calendar-complete non-promo baseline.

## 2. Core KPI Definitions

| KPI | Formula | Interpretation |
|---|---|---|
| **Promo Avg Daily Revenue** | `SUM(promo_window_net_revenue) / promo_duration_days` | Average daily net sales during `[start_date, end_date]` for the target category. |
| **Non-Promo Baseline Avg Daily Revenue** | `SUM(non_promo_calendar_net_revenue) / COUNT(non_promo_calendar_days)` | Full-year baseline using `DIM_DATE` left join so zero-sales days count as `$0`. |
| **Uplift vs Baseline (%)** | `((Promo_Avg - Baseline_Avg) / Baseline_Avg) * 100` | Primary campaign lift relative to steady-state non-promo demand. |
| **Uplift vs Pre-Promo (%)** | `((Promo_Avg - Pre_Window_Avg) / Pre_Window_Avg) * 100` | Immediate before/after comparison using equal-length pre-promo window. |
| **Outlier-Adjusted Uplift (%)** | `Uplift vs Baseline (%)` recomputed excluding `is_outlier_day = 1` | Isolates repeatable promotional lift from one-off viral/bulk anomalies. |
| **Overlap-Isolated Uplift (%)** | `Uplift vs Baseline (%)` recomputed excluding `is_overlap_day = 1` | Isolates single-campaign performance on non-overlapping dates. |
| **Margin Uplift vs Baseline (%)** | `((Promo_Avg_Margin - Baseline_Avg_Margin) / Baseline_Avg_Margin) * 100` | Verifies whether incremental volume offsets discount cost. |
| **Post-Promo Change vs Pre (%)** | `((Post_Window_Avg - Pre_Window_Avg) / Pre_Window_Avg) * 100` | Detects post-promotion pull-forward dip ("hangover"). |

## 3. Measurable Acceptance Criteria
1. Uplift percentage (`uplift_vs_baseline_pct` and `uplift_vs_pre_pct`) calculated for all 8 promotions.
2. Python and SQL conditional aggregation outputs match within `<= 0.02` percentage points (verified at `0.00` diff).
3. Overlapping promotions, zero-sales days, and outlier days explicitly handled, documented, and unit-tested.
4. Interactive dashboard compares promo performance against baseline with category, region, channel, and edge-case toggles.
