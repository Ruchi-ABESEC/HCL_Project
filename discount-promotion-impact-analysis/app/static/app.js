/* Interactive Analytics Dashboard Client (Vanilla JS + Zero-Dependency SVG Charts) */

const state = {
  category: "All",
  region: "All",
  channel: "All",
  exclude_outliers: false,
  exclude_overlaps: false,
  selectedPromoId: "PROMO_02",
  promotions: [],
  edgeCasesLoaded: false,
};

const fmtCurrency = (v) =>
  "$" + Number(v || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fmtCompact = (v) => {
  const n = Number(v || 0);
  if (Math.abs(n) >= 1_000_000) return "$" + (n / 1_000_000).toFixed(2) + "M";
  if (Math.abs(n) >= 1_000) return "$" + (n / 1_000).toFixed(1) + "k";
  return "$" + n.toFixed(0);
};
const fmtInt = (v) => Number(v || 0).toLocaleString("en-US");
const fmtPct = (v) => (Number(v) >= 0 ? "+" : "") + Number(v || 0).toFixed(2) + "%";

const tooltip = document.getElementById("tooltip");
function showTip(evt, html) {
  tooltip.innerHTML = html;
  tooltip.style.display = "block";
  const x = Math.min(evt.clientX + 14, window.innerWidth - 270);
  const y = Math.min(evt.clientY + 14, window.innerHeight - 120);
  tooltip.style.left = x + "px";
  tooltip.style.top = y + "px";
}
function hideTip() {
  tooltip.style.display = "none";
}

async function fetchJSON(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

function buildOverviewQuery() {
  const qs = new URLSearchParams({
    category: state.category,
    region: state.region,
    channel: state.channel,
    exclude_outliers: state.exclude_outliers ? "1" : "0",
    exclude_overlaps: state.exclude_overlaps ? "1" : "0",
  });
  return `/api/overview?${qs.toString()}`;
}

function renderKPIs(kpis) {
  const cards = [
    {
      label: "Total Net Revenue",
      value: fmtCurrency(kpis.total_net_revenue),
      sub: `${fmtInt(kpis.total_orders)} orders · ${fmtInt(kpis.total_units)} units`,
      cls: "",
    },
    {
      label: "Overall Promo Uplift",
      value: fmtPct(kpis.overall_uplift_pct),
      sub: `Promo ${fmtCurrency(kpis.promo_avg_daily_revenue)}/day vs Base ${fmtCurrency(kpis.baseline_avg_daily_revenue)}/day`,
      cls: "emerald",
    },
    {
      label: "Total Gross Margin",
      value: fmtCurrency(kpis.total_gross_margin),
      sub: `Margin Rate: ${Number(kpis.gross_margin_pct).toFixed(2)}%`,
      cls: "emerald",
    },
    {
      label: "Promo Revenue Share",
      value: `${Number(kpis.promo_revenue_share_pct).toFixed(2)}%`,
      sub: `Discount Cost: ${fmtCurrency(kpis.total_discount_cost)}`,
      cls: "indigo",
    },
    {
      label: "Calendar Coverage",
      value: `${kpis.active_days} days`,
      sub: `Includes ${kpis.zero_sales_days} zero-sales days ($0)`,
      cls: "amber",
    },
  ];
  document.getElementById("kpi-grid").innerHTML = cards
    .map(
      (c) => `
    <div class="kpi-card ${c.cls}">
      <div class="kpi-label">${c.label}</div>
      <div class="kpi-value">${c.value}</div>
      <div class="kpi-sub">${c.sub}</div>
    </div>`
    )
    .join("");
}

function renderDailyChart(daily, baselineAvg) {
  const container = document.getElementById("chart-daily");
  if (!daily.length) {
    container.innerHTML = "<p>No daily data for current filter.</p>";
    return;
  }
  const W = 1200;
  const H = 290;
  const pad = { top: 18, right: 20, bottom: 32, left: 64 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const maxRev = Math.max(...daily.map((d) => d.net_revenue), baselineAvg * 1.4, 100);
  const xScale = (i) => pad.left + (i / Math.max(daily.length - 1, 1)) * plotW;
  const yScale = (v) => pad.top + plotH - (v / maxRev) * plotH;

  // Promo window shaded bands
  let promoBands = "";
  let inBand = false;
  let bandStart = 0;
  daily.forEach((d, i) => {
    if (d.is_promo_calendar_day === 1 && !inBand) {
      inBand = true;
      bandStart = i;
    } else if ((d.is_promo_calendar_day === 0 || i === daily.length - 1) && inBand) {
      const endIdx = d.is_promo_calendar_day === 1 ? i : i - 1;
      const x1 = xScale(bandStart);
      const x2 = xScale(endIdx) + (plotW / daily.length);
      promoBands += `<rect x="${x1.toFixed(1)}" y="${pad.top}" width="${Math.max(x2 - x1, 2).toFixed(1)}" height="${plotH}" fill="rgba(129,140,248,0.14)" />`;
      inBand = false;
    }
  });

  // Grid lines
  let grid = "";
  for (let t = 0; t <= 4; t++) {
    const val = (maxRev / 4) * t;
    const y = yScale(val);
    grid += `<line x1="${pad.left}" y1="${y.toFixed(1)}" x2="${W - pad.right}" y2="${y.toFixed(1)}" stroke="#24324a" stroke-dasharray="3 3" />`;
    grid += `<text x="${pad.left - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#94a3b8">${fmtCompact(val)}</text>`;
  }

  // Month labels
  let monthTicks = "";
  let prevM = -1;
  daily.forEach((d, i) => {
    if (d.month_num !== prevM) {
      prevM = d.month_num;
      const x = xScale(i);
      monthTicks += `<text x="${x.toFixed(1)}" y="${H - 10}" font-size="11" fill="#94a3b8">${d.month_name}</text>`;
    }
  });

  // Line path
  const points = daily.map((d, i) => `${xScale(i).toFixed(1)},${yScale(d.net_revenue).toFixed(1)}`).join(" ");
  const baseY = yScale(baselineAvg);

  // Highlight markers for zero-sales and outlier days + invisible hover targets
  let markers = "";
  daily.forEach((d, i) => {
    const cx = xScale(i);
    const cy = yScale(d.net_revenue);
    if (d.is_outlier_day === 1) {
      markers += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="5" fill="#111827" stroke="#fbbf24" stroke-width="2.5" />`;
    } else if (d.is_zero_sales_day === 1) {
      markers += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4.5" fill="#fb7185" stroke="#111827" stroke-width="1.5" />`;
    }
    markers += `<rect class="daily-hover" data-idx="${i}" x="${(cx - 2).toFixed(1)}" y="${pad.top}" width="4" height="${plotH}" fill="transparent" />`;
  });

  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;">
      ${grid}
      ${promoBands}
      <line x1="${pad.left}" y1="${baseY.toFixed(1)}" x2="${W - pad.right}" y2="${baseY.toFixed(1)}" stroke="#34d399" stroke-width="1.8" stroke-dasharray="6 4" />
      <polyline fill="none" stroke="#60a5fa" stroke-width="2" points="${points}" />
      ${markers}
      ${monthTicks}
    </svg>
  `;

  container.querySelectorAll(".daily-hover").forEach((el) => {
    el.addEventListener("mousemove", (evt) => {
      const d = daily[Number(el.dataset.idx)];
      const tags = [];
      if (d.is_promo_calendar_day) tags.push(`Promo: ${d.active_promo_ids}`);
      if (d.is_overlap_day) tags.push("OVERLAP DAY");
      if (d.is_outlier_day) tags.push(`OUTLIER (z=${d.z_score})`);
      if (d.is_zero_sales_day) tags.push("ZERO-SALES DAY");
      showTip(
        evt,
        `<strong>${d.order_date}</strong><br/>Net Revenue: <b>${fmtCurrency(d.net_revenue)}</b><br/>Orders: ${d.order_count} &middot; Units: ${d.total_units}${
          tags.length ? "<br/><span style='color:#93c5fd'>" + tags.join(" | ") + "</span>" : ""
        }`
      );
    });
    el.addEventListener("mouseleave", hideTip);
  });
}

function renderCategoryChartAndTable(categories) {
  const container = document.getElementById("chart-category");
  const W = 580;
  const H = 220;
  const pad = { top: 14, right: 20, bottom: 28, left: 112 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const maxCat = Math.max(...categories.map((c) => Math.max(c.promo_revenue, c.non_promo_revenue)), 100);
  const rowH = plotH / Math.max(categories.length, 1);
  let bars = "";
  for (let t = 0; t <= 4; t++) {
    const val = (maxCat / 4) * t;
    const x = pad.left + (val / maxCat) * plotW;
    bars += `<line x1="${x.toFixed(1)}" y1="${pad.top}" x2="${x.toFixed(1)}" y2="${H - pad.bottom}" stroke="#24324a" />`;
    bars += `<text x="${x.toFixed(1)}" y="${H - 10}" text-anchor="middle" font-size="10.5" fill="#94a3b8">${fmtCompact(val)}</text>`;
  }

  categories.forEach((c, idx) => {
    const y0 = pad.top + idx * rowH + 4;
    const bh = Math.max((rowH - 12) / 2, 6);
    const pw = (c.promo_revenue / maxCat) * plotW;
    const nw = (c.non_promo_revenue / maxCat) * plotW;
    bars += `<text x="${pad.left - 8}" y="${(y0 + bh + 2).toFixed(1)}" text-anchor="end" font-size="11.5" font-weight="600" fill="#e2e8f0">${c.category}</text>`;
    bars += `<rect class="cat-bar" data-cat="${c.category}" data-type="Promo" data-val="${c.promo_revenue}" x="${pad.left}" y="${y0.toFixed(1)}" width="${pw.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="#818cf8" />`;
    bars += `<rect class="cat-bar" data-cat="${c.category}" data-type="Non-Promo" data-val="${c.non_promo_revenue}" x="${pad.left}" y="${(y0 + bh + 2).toFixed(1)}" width="${nw.toFixed(1)}" height="${bh.toFixed(1)}" rx="3" fill="#475569" />`;
  });

  container.innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;">${bars}</svg>`;
  container.querySelectorAll(".cat-bar").forEach((el) => {
    el.addEventListener("mousemove", (evt) => {
      showTip(evt, `<strong>${el.dataset.cat}</strong><br/>${el.dataset.type}: <b>${fmtCurrency(el.dataset.val)}</b>`);
    });
    el.addEventListener("mouseleave", hideTip);
  });

  document.getElementById("tbl-category").innerHTML = `
    <thead>
      <tr>
        <th>Category</th>
        <th class="num">Promo Rev</th>
        <th class="num">Non-Promo Rev</th>
        <th class="num">Promo Margin %</th>
        <th class="num">Non-Promo Margin %</th>
      </tr>
    </thead>
    <tbody>
      ${categories
        .map(
          (c) => `
        <tr>
          <td><strong>${c.category}</strong></td>
          <td class="num">${fmtCurrency(c.promo_revenue)}</td>
          <td class="num">${fmtCurrency(c.non_promo_revenue)}</td>
          <td class="num"><span class="pill pill-blue">${c.promo_margin_pct ?? 0}%</span></td>
          <td class="num">${c.non_promo_margin_pct ?? 0}%</td>
        </tr>`
        )
        .join("")}
    </tbody>
  `;
}

function renderMonthlyChart(monthly) {
  const container = document.getElementById("chart-monthly");
  const W = 580;
  const H = 310;
  const pad = { top: 18, right: 16, bottom: 32, left: 60 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const maxM = Math.max(...monthly.map((m) => m.net_revenue), 100);
  const colW = plotW / Math.max(monthly.length, 1);

  let svg = "";
  for (let t = 0; t <= 4; t++) {
    const val = (maxM / 4) * t;
    const y = pad.top + plotH - (val / maxM) * plotH;
    svg += `<line x1="${pad.left}" y1="${y.toFixed(1)}" x2="${W - pad.right}" y2="${y.toFixed(1)}" stroke="#24324a" stroke-dasharray="3 3" />`;
    svg += `<text x="${pad.left - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#94a3b8">${fmtCompact(val)}</text>`;
  }

  monthly.forEach((m, i) => {
    const x = pad.left + i * colW + colW * 0.16;
    const bw = colW * 0.68;
    const totalH = (m.net_revenue / maxM) * plotH;
    const promoH = (m.promo_revenue / maxM) * plotH;
    const nonPromoH = totalH - promoH;

    const yNon = pad.top + plotH - totalH;
    const yPromo = pad.top + plotH - promoH;

    svg += `<rect class="m-bar" data-idx="${i}" x="${x.toFixed(1)}" y="${yNon.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(nonPromoH, 0).toFixed(1)}" fill="#334155" rx="2" />`;
    svg += `<rect class="m-bar" data-idx="${i}" x="${x.toFixed(1)}" y="${yPromo.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(promoH, 0).toFixed(1)}" fill="#818cf8" rx="2" />`;
    svg += `<text x="${(x + bw / 2).toFixed(1)}" y="${H - 10}" text-anchor="middle" font-size="11" fill="#94a3b8">${m.month_name}</text>`;
  });

  container.innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;">${svg}</svg>`;
  container.querySelectorAll(".m-bar").forEach((el) => {
    el.addEventListener("mousemove", (evt) => {
      const m = monthly[Number(el.dataset.idx)];
      showTip(
        evt,
        `<strong>${m.month_name} 2025</strong><br/>Total: <b>${fmtCurrency(m.net_revenue)}</b><br/>Promo: ${fmtCurrency(m.promo_revenue)}<br/>Non-Promo: ${fmtCurrency(m.non_promo_revenue)}`
      );
    });
    el.addEventListener("mouseleave", hideTip);
  });
}

async function loadOverview() {
  const data = await fetchJSON(buildOverviewQuery());
  renderKPIs(data.kpis);
  renderDailyChart(data.daily, data.kpis.baseline_avg_daily_revenue);
  renderCategoryChartAndTable(data.categories);
  renderMonthlyChart(data.monthly);
}

async function loadPromotions() {
  const { promotions } = await fetchJSON("/api/promotions");
  state.promotions = promotions;
  renderPromotionsTable();
  await loadPromotionDetail(state.selectedPromoId);
}

function renderPromotionsTable() {
  const rows = state.promotions;
  document.getElementById("tbl-promos").innerHTML = `
    <thead>
      <tr>
        <th>Campaign</th>
        <th>Category</th>
        <th class="num">Disc %</th>
        <th>Dates</th>
        <th class="num">Promo / Day</th>
        <th class="num">Before / Day</th>
        <th class="num">Baseline / Day</th>
        <th class="num">Uplift vs Base</th>
        <th class="num">Excl Outliers</th>
        <th class="num">Margin Uplift</th>
        <th class="num">Incr. Margin</th>
      </tr>
    </thead>
    <tbody>
      ${rows
        .map((p) => {
          const sel = p.promo_id === state.selectedPromoId ? "selected-row" : "";
          const flags = [];
          if (p.overlap_days_in_window > 0) flags.push(`<span class="pill pill-amber">${p.overlap_days_in_window}d overlap</span>`);
          if (p.zero_sales_days_in_window > 0) flags.push(`<span class="pill pill-rose">${p.zero_sales_days_in_window}d $0</span>`);
          if (p.outlier_days_in_window > 0) flags.push(`<span class="pill pill-blue">${p.outlier_days_in_window}d outlier</span>`);
          return `
            <tr class="clickable-row ${sel}" data-pid="${p.promo_id}">
              <td>
                <strong>${p.promo_name}</strong><br/>
                <span style="font-size:11px;color:#94a3b8">${p.promo_id} ${flags.join(" ")}</span>
              </td>
              <td>${p.target_category}</td>
              <td class="num">${p.discount_pct}%</td>
              <td style="white-space:nowrap">${p.start_date} &rarr; ${p.end_date} (${p.duration_days}d)</td>
              <td class="num"><strong>${fmtCurrency(p.promo_avg_daily_rev)}</strong></td>
              <td class="num">${fmtCurrency(p.pre_avg_daily_rev)}</td>
              <td class="num">${fmtCurrency(p.baseline_avg_daily_rev)}</td>
              <td class="num"><span class="pill pill-green">${fmtPct(p.uplift_vs_baseline_pct)}</span></td>
              <td class="num"><span class="pill pill-blue">${fmtPct(p.uplift_excl_outliers_pct)}</span></td>
              <td class="num">${fmtPct(p.margin_uplift_vs_baseline_pct)}</td>
              <td class="num"><strong>${fmtCurrency(p.incremental_margin)}</strong></td>
            </tr>`;
        })
        .join("")}
    </tbody>
  `;

  document.querySelectorAll("#tbl-promos tr[data-pid]").forEach((tr) => {
    tr.addEventListener("click", async () => {
      state.selectedPromoId = tr.dataset.pid;
      renderPromotionsTable();
      await loadPromotionDetail(state.selectedPromoId);
    });
  });
}

async function loadPromotionDetail(promoId) {
  const detail = await fetchJSON(`/api/promotion/${promoId}`);
  const p = detail.promotion;
  document.getElementById("detail-title").textContent = `${p.promo_name} (${p.target_category}, ${p.discount_pct}% Off)`;
  document.getElementById("detail-subtitle").textContent =
    `Before: ${fmtCurrency(p.pre_avg_daily_rev)}/day | Promo: ${fmtCurrency(p.promo_avg_daily_rev)}/day | After: ${fmtCurrency(p.post_avg_daily_rev)}/day | Uplift vs Pre: ${fmtPct(p.uplift_vs_pre_pct)}`;

  const traj = detail.trajectory;
  const container = document.getElementById("chart-trajectory");
  const W = 580;
  const H = 260;
  const pad = { top: 18, right: 16, bottom: 32, left: 58 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const maxV = Math.max(...traj.map((d) => d.net_revenue), p.baseline_avg_daily_rev * 1.2, 100);
  const colW = plotW / Math.max(traj.length, 1);
  const phaseColor = { Before: "#475569", Promo: "#818cf8", After: "#38bdf8" };

  let svg = "";
  for (let t = 0; t <= 4; t++) {
    const val = (maxV / 4) * t;
    const y = pad.top + plotH - (val / maxV) * plotH;
    svg += `<line x1="${pad.left}" y1="${y.toFixed(1)}" x2="${W - pad.right}" y2="${y.toFixed(1)}" stroke="#24324a" stroke-dasharray="3 3" />`;
    svg += `<text x="${pad.left - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="10.5" fill="#94a3b8">${fmtCompact(val)}</text>`;
  }

  traj.forEach((d, i) => {
    const x = pad.left + i * colW + colW * 0.14;
    const bw = Math.max(colW * 0.72, 3);
    const bh = (d.net_revenue / maxV) * plotH;
    const y = pad.top + plotH - bh;
    const col = d.is_outlier_day ? "#fbbf24" : phaseColor[d.period_phase] || "#818cf8";
    svg += `<rect class="traj-bar" data-idx="${i}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(bh, 1.5).toFixed(1)}" fill="${col}" rx="2" />`;
    if (i === 0 || i === traj.length - 1 || i === Math.floor(traj.length / 2)) {
      svg += `<text x="${(x + bw / 2).toFixed(1)}" y="${H - 10}" text-anchor="middle" font-size="10" fill="#94a3b8">${d.order_date.slice(5)}</text>`;
    }
  });

  const baseY = pad.top + plotH - (p.baseline_avg_daily_rev / maxV) * plotH;
  svg += `<line x1="${pad.left}" y1="${baseY.toFixed(1)}" x2="${W - pad.right}" y2="${baseY.toFixed(1)}" stroke="#34d399" stroke-width="2" stroke-dasharray="6 4" />`;

  container.innerHTML = `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;">${svg}</svg>`;
  container.querySelectorAll(".traj-bar").forEach((el) => {
    el.addEventListener("mousemove", (evt) => {
      const d = traj[Number(el.dataset.idx)];
      showTip(
        evt,
        `<strong>${d.order_date} (${d.period_phase})</strong><br/>Net Revenue: <b>${fmtCurrency(d.net_revenue)}</b><br/>Orders: ${d.orders} &middot; Units: ${d.units}`
      );
    });
    el.addEventListener("mouseleave", hideTip);
  });

  document.getElementById("tbl-promo-products").innerHTML = `
    <thead>
      <tr>
        <th>Product</th>
        <th>Subcategory</th>
        <th class="num">Units</th>
        <th class="num">Net Rev</th>
        <th class="num">Discount</th>
        <th class="num">Margin</th>
      </tr>
    </thead>
    <tbody>
      ${detail.products
        .slice(0, 10)
        .map(
          (pr) => `
        <tr>
          <td><strong>${pr.product_name}</strong></td>
          <td>${pr.subcategory}</td>
          <td class="num">${pr.units}</td>
          <td class="num">${fmtCurrency(pr.net_revenue)}</td>
          <td class="num">${fmtCurrency(pr.discount_cost)}</td>
          <td class="num">${fmtCurrency(pr.gross_margin)}</td>
        </tr>`
        )
        .join("")}
    </tbody>
  `;
}

async function loadEdgeCases() {
  if (state.edgeCasesLoaded) return;
  const data = await fetchJSON("/api/edge-cases");
  state.edgeCasesLoaded = true;

  const { audit, edge_summary } = data;
  document.getElementById("edge-kpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Raw &rarr; Clean Rows</div><div class="kpi-value">${fmtInt(audit.raw_sales_rows)} &rarr; ${fmtInt(audit.clean_sales_rows)}</div><div class="kpi-sub">${audit.duplicate_rows_removed} duplicates &amp; ${audit.negative_or_invalid_rows_removed} invalid removed</div></div>
    <div class="kpi-card amber"><div class="kpi-label">Overlapping Promo Days</div><div class="kpi-value">${edge_summary.overlap_days_count} days</div><div class="kpi-sub">Priority rank attribution prevents double-counting</div></div>
    <div class="kpi-card"><div class="kpi-label">Zero-Sales Days</div><div class="kpi-value">${edge_summary.zero_sales_days_count} days</div><div class="kpi-sub">Preserved as $0 via 365-day DIM_DATE spine</div></div>
    <div class="kpi-card emerald"><div class="kpi-label">Outlier Days Flagged</div><div class="kpi-value">${edge_summary.outlier_days_count} days</div><div class="kpi-sub">Upper Fence: ${fmtCurrency(edge_summary.outlier_upper_fence)} (Q3+3&times;IQR)</div></div>
  `;

  document.getElementById("tbl-overlaps").innerHTML = `
    <thead><tr><th>Date</th><th>Active Campaigns</th><th class="num">Orders</th><th class="num">Net Rev</th><th class="num">Discount</th></tr></thead>
    <tbody>${data.overlap_days
      .map(
        (r) => `<tr><td>${r.order_date} (${r.day_name})</td><td><span class="pill pill-amber">${r.active_promo_ids}</span></td><td class="num">${r.order_count}</td><td class="num">${fmtCurrency(r.total_net_revenue)}</td><td class="num">${fmtCurrency(r.total_discount_amount)}</td></tr>`
      )
      .join("")}</tbody>`;

  document.getElementById("tbl-zero-days").innerHTML = `
    <thead><tr><th>Date</th><th>Day</th><th>Month</th><th>Inside Promo?</th><th class="num">Recorded Rev</th></tr></thead>
    <tbody>${data.zero_days
      .map(
        (r) => `<tr><td><strong>${r.order_date}</strong></td><td>${r.day_name}</td><td>${r.month_name}</td><td>${r.is_promo_calendar_day ? `<span class="pill pill-rose">${r.active_promo_ids}</span>` : "Non-Promo"}</td><td class="num">$0.00</td></tr>`
      )
      .join("")}</tbody>`;

  document.getElementById("tbl-outliers").innerHTML = `
    <thead><tr><th>Date</th><th>Campaign Context</th><th class="num">Orders</th><th class="num">Net Rev</th><th class="num">Z-Score</th></tr></thead>
    <tbody>${data.outlier_days
      .map(
        (r) => `<tr><td><strong>${r.order_date}</strong></td><td>${r.active_promo_ids || "Non-Promo Spike"}</td><td class="num">${r.order_count}</td><td class="num"><strong>${fmtCurrency(r.total_net_revenue)}</strong></td><td class="num"><span class="pill pill-amber">${r.z_score}</span></td></tr>`
      )
      .join("")}</tbody>`;

  const auditRows = [
    ["Raw sales transactions ingested", fmtInt(audit.raw_sales_rows)],
    ["Non-ISO date formats standardized (DD/MM/YYYY)", fmtInt(audit.standardized_non_iso_dates)],
    ["Exact duplicate transaction_id rows dropped", fmtInt(audit.duplicate_rows_removed)],
    ["Negative quantity / invalid POS rows dropped", fmtInt(audit.negative_or_invalid_rows_removed)],
    ["Missing region values imputed as 'Unknown'", fmtInt(audit.missing_regions_imputed)],
    ["Inconsistent discount_flag=1 rows fixed", fmtInt(audit.inconsistent_discount_flags_fixed)],
    ["Final clean fact_sales rows", fmtInt(audit.clean_sales_rows)],
  ];
  document.getElementById("tbl-audit").innerHTML = `
    <thead><tr><th>ETL Audit Step</th><th class="num">Count</th></tr></thead>
    <tbody>${auditRows.map(([k, v]) => `<tr><td>${k}</td><td class="num"><strong>${v}</strong></td></tr>`).join("")}</tbody>`;

  document.getElementById("pre-sql").textContent = data.oracle_sql;
  document.getElementById("pre-dax").textContent = data.dax_measures;
}

// Wire up tabs & slicers
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    if (btn.dataset.tab === "edge-cases" || btn.dataset.tab === "sql-dax") {
      loadEdgeCases();
    }
  });
});

["slicer-category", "slicer-region", "slicer-channel"].forEach((id) => {
  document.getElementById(id).addEventListener("change", (e) => {
    const key = id.replace("slicer-", "");
    state[key] = e.target.value;
    loadOverview();
  });
});

document.getElementById("toggle-outliers").addEventListener("change", (e) => {
  state.exclude_outliers = e.target.checked;
  loadOverview();
});

document.getElementById("toggle-overlaps").addEventListener("change", (e) => {
  state.exclude_overlaps = e.target.checked;
  loadOverview();
});

document.getElementById("btn-reset").addEventListener("click", () => {
  state.category = "All";
  state.region = "All";
  state.channel = "All";
  state.exclude_outliers = false;
  state.exclude_overlaps = false;
  document.getElementById("slicer-category").value = "All";
  document.getElementById("slicer-region").value = "All";
  document.getElementById("slicer-channel").value = "All";
  document.getElementById("toggle-outliers").checked = false;
  document.getElementById("toggle-overlaps").checked = false;
  loadOverview();
});

// Boot
Promise.all([loadOverview(), loadPromotions(), loadEdgeCases()]).catch((err) => {
  console.error("Dashboard init failed:", err);
});
