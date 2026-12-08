let dashboardData = null;
let currentYearStart = null;
let currentRatioMode = "box";
let currentGenreMetric = "count";
let currentGenreLimit = 15;
let minReviewsThreshold = 30;

const charts = {};

function fmtNum(n) {
  return n == null ? "-" : Number(n).toLocaleString("zh-TW");
}

function getSlice() {
  return dashboardData.slices.all;
}

function initCharts() {
  charts.year = echarts.init(document.getElementById("chart-year"));
  charts.reviews = echarts.init(document.getElementById("chart-reviews"));
  charts.ratio = echarts.init(document.getElementById("chart-ratio"));
  charts.scatter = echarts.init(document.getElementById("chart-scatter"));
  charts.genre = echarts.init(document.getElementById("chart-genre"));
  charts.owners = echarts.init(document.getElementById("chart-owners"));

  window.addEventListener("resize", () => {
    Object.values(charts).forEach((c) => c.resize());
  });
}

function initDynamicMetaAndControls() {
  const meta = dashboardData.meta || {};
  minReviewsThreshold = meta.min_reviews_threshold || 30;

  if (meta.source_url) {
    const link = document.getElementById("source-link");
    link.href = meta.source_url;
  }

  const allKpi = dashboardData.slices.all.kpi;
  const generatedText = meta.generated_at ? `資料產出：${meta.generated_at}` : "";
  document.getElementById("dataset-meta").textContent =
    `收錄 ${fmtNum(allKpi.total_games)} 款遊戲${generatedText ? " · " + generatedText : ""}`;

  document.getElementById("kpi-ge-label").textContent = `具代表性評論遊戲（≥ ${minReviewsThreshold} 則）`;
  document.getElementById("kpi-ratio-label").textContent = `玩家好評率中位數（≥ ${minReviewsThreshold} 則）`;
  document.getElementById("kpi-playtime-label").textContent = `持續遊玩時間中位數（≥ ${minReviewsThreshold} 則）`;

  // 動態產生年份起始選項，確保未來資料集擴增至 2027+ 年仍可正常運作
  const years = dashboardData.slices.all.year_trend.years;
  const minYear = years[0];
  const maxYear = years[years.length - 1];
  const select = document.getElementById("year-start");
  select.innerHTML = "";

  const candidates = [
    { value: minYear, label: `${minYear} (全部，共 ${minYear}–${maxYear})` },
    { value: maxYear - 15, label: `${maxYear - 15} 起` },
    { value: maxYear - 10, label: `${maxYear - 10} 起` },
    { value: maxYear - 5, label: `${maxYear - 5} 起` },
  ].filter((opt, idx, arr) => {
    if (idx === 0) return true;
    return opt.value > minYear && opt.value < maxYear && arr.findIndex((o) => o.value === opt.value) === idx;
  });

  const defaultYear = candidates.length >= 3 ? candidates[candidates.length - 2].value : minYear;
  currentYearStart = defaultYear;

  candidates.forEach((opt) => {
    const el = document.createElement("option");
    el.value = opt.value;
    el.textContent = opt.label;
    if (opt.value === defaultYear) el.selected = true;
    select.appendChild(el);
  });
}

function renderKPIs(slice) {
  const k = slice.kpi;
  document.getElementById("kpi-total").textContent = fmtNum(k.total_games);
  document.getElementById("kpi-with-reviews").textContent = `有評論者 ${fmtNum(k.games_with_reviews)} 款`;
  document.getElementById("kpi-ge30").textContent = fmtNum(k.games_ge_30);
  document.getElementById("kpi-ratio").textContent =
    k.median_positive_ratio_ge_30 != null ? `${k.median_positive_ratio_ge_30}%` : "-";
  if (k.median_playtime_ge_30 != null) {
    const hrs = (k.median_playtime_ge_30 / 60).toFixed(1);
    document.getElementById("kpi-playtime").textContent = `${fmtNum(k.median_playtime_ge_30)} 分`;
    document.getElementById("kpi-playtime-sub").textContent = `約 ${hrs} 小時（樣本 ${fmtNum(k.games_playtime_ge_30)} 款）`;
  } else {
    document.getElementById("kpi-playtime").textContent = "-";
    document.getElementById("kpi-playtime-sub").textContent = "-";
  }
}

function renderYearChart(slice) {
  const years = [];
  const counts = [];
  slice.year_trend.years.forEach((y, i) => {
    if (y >= currentYearStart) {
      years.push(y);
      counts.push(slice.year_trend.counts[i]);
    }
  });

  charts.year.setOption(
    {
      backgroundColor: "transparent",
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      grid: { left: 55, right: 20, top: 20, bottom: 35 },
      xAxis: {
        type: "category",
        data: years,
        axisLabel: { color: "#94a3b8" },
        axisLine: { lineStyle: { color: "#334155" } },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: "#94a3b8" },
        splitLine: { lineStyle: { color: "#1e293b", type: "dashed" } },
      },
      series: [
        {
          name: "發行遊戲數",
          type: "bar",
          data: counts,
          itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] },
        },
      ],
    },
    true
  );
}

function renderReviewsChart(slice) {
  const buckets = slice.review_buckets || [];
  const total = slice.kpi.total_games || 0;
  const badge = document.getElementById("review-total-badge");
  if (badge) {
    badge.textContent = `n = ${fmtNum(total)}`;
  }

  const palette = ["#f87171", "#fbbf24", "#38bdf8", "#34d399", "#a78bfa"];
  const labels = buckets.map((b) => `${b.label} 則`);
  const barData = buckets.map((b, i) => ({
    value: b.count,
    itemStyle: {
      color: palette[i % palette.length],
      borderRadius: [4, 4, 0, 0],
    },
  }));

  charts.reviews.setOption(
    {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: (params) => {
          const p = params[0];
          const cnt = p.value;
          const pct = total > 0 ? ((cnt / total) * 100).toFixed(1) : "0.0";
          return `<strong>${p.name}</strong><br/>遊戲款數：${fmtNum(cnt)} 款<br/>佔比：${pct}%`;
        },
      },
      grid: { left: 20, right: 20, top: 38, bottom: 45, containLabel: true },
      xAxis: {
        type: "category",
        name: "評論數區間（對數級距）",
        nameLocation: "middle",
        nameGap: 28,
        nameTextStyle: { color: "#94a3b8" },
        data: labels,
        axisLabel: { color: "#e2e8f0" },
        axisLine: { lineStyle: { color: "#334155" } },
      },
      yAxis: {
        type: "value",
        name: "遊戲款數",
        nameTextStyle: { color: "#94a3b8" },
        axisLabel: { color: "#94a3b8" },
        splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
      },
      series: [
        {
          name: "遊戲款數",
          type: "bar",
          barWidth: "52%",
          data: barData,
          label: {
            show: true,
            position: "top",
            color: "#e2e8f0",
            fontSize: 12,
            lineHeight: 16,
            formatter: (p) => {
              const pct = total > 0 ? ((p.value / total) * 100).toFixed(1) : "0.0";
              return `${fmtNum(p.value)}\n(${pct}%)`;
            },
          },
        },
      ],
    },
    true
  );
}

function renderRatioChart(slice) {
  const dist = slice.positive_ratio_dist;
  const th = minReviewsThreshold;
  if (currentRatioMode === "box") {
    const tiers = dist.tiers && dist.tiers.length ? dist.tiers : null;
    const xLabels = tiers
      ? tiers.map((t) => `${t.label}\nn=${fmtNum(t.n)}`)
      : [
          `未過濾 (>0 則)\nn=${fmtNum(dist.unfiltered.n)}`,
          `過濾後 (≥${th} 則)\nn=${fmtNum(dist.filtered_30.n)}`,
        ];
    const boxData = tiers ? tiers.map((t) => t.box) : [dist.unfiltered.box, dist.filtered_30.box];
    charts.ratio.setOption(
      {
        backgroundColor: "transparent",
        tooltip: {
          trigger: "item",
          formatter: (p) => {
            const d = p.data;
            return `<strong>${p.name}</strong><br/>最大值: ${d[5].toFixed(1)}%<br/>Q3: ${d[4].toFixed(1)}%<br/>中位數: ${d[3].toFixed(1)}%<br/>Q1: ${d[2].toFixed(1)}%<br/>最小值: ${d[1].toFixed(1)}%`;
          },
        },
        grid: { left: 60, right: 30, top: 30, bottom: 45 },
        xAxis: {
          type: "category",
          data: xLabels,
          axisLabel: { color: "#e2e8f0", lineHeight: 18 },
          axisLine: { lineStyle: { color: "#334155" } },
        },
        yAxis: {
          type: "value",
          min: 0,
          max: 100,
          axisLabel: { color: "#94a3b8", formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
        },
        series: [
          {
            name: "好評率 (%)",
            type: "boxplot",
            data: boxData,
            itemStyle: {
              color: "rgba(56, 189, 248, 0.25)",
              borderColor: "#38bdf8",
              borderWidth: 2,
            },
          },
        ],
      },
      true
    );
  } else {
    const labels = [
      "0-10%",
      "10-20%",
      "20-30%",
      "30-40%",
      "40-50%",
      "50-60%",
      "60-70%",
      "70-80%",
      "80-90%",
      "90-100%",
    ];
    const uPct = dist.unfiltered.hist.map((c) =>
      dist.unfiltered.n ? Number(((c / dist.unfiltered.n) * 100).toFixed(2)) : 0
    );
    const fPct = dist.filtered_30.hist.map((c) =>
      dist.filtered_30.n ? Number(((c / dist.filtered_30.n) * 100).toFixed(2)) : 0
    );
    charts.ratio.setOption(
      {
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
        legend: { data: ["未過濾 (>0 則)", `過濾後 (≥${th} 則)`], textStyle: { color: "#cbd5e1" } },
        grid: { left: 55, right: 20, top: 40, bottom: 35 },
        xAxis: {
          type: "category",
          data: labels,
          axisLabel: { color: "#94a3b8", fontSize: 11 },
          axisLine: { lineStyle: { color: "#334155" } },
        },
        yAxis: {
          type: "value",
          axisLabel: { color: "#94a3b8", formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
        },
        series: [
          { name: "未過濾 (>0 則)", type: "bar", data: uPct, itemStyle: { color: "#94a3b8" } },
          { name: `過濾後 (≥${th} 則)`, type: "bar", data: fPct, itemStyle: { color: "#38bdf8" } },
        ],
      },
      true
    );
  }
}

function renderScatterChart(slice) {
  const pv = slice.playtime_vs_ratio;
  document.getElementById("rho-badge").textContent =
    pv.spearman_rho != null
      ? `Spearman ρ = ${pv.spearman_rho} (n=${fmtNum(pv.n)})`
      : "Spearman ρ = -";

  charts.scatter.setOption(
    {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item",
        formatter: (p) => {
          const [pt, ratio, rev, name] = p.data;
          return `<strong>${name}</strong><br/>遊玩中位數: ${fmtNum(pt)} 分鐘 (${(pt / 60).toFixed(1)} 小時)<br/>好評率: ${ratio}%<br/>總評論數: ${fmtNum(rev)}`;
        },
      },
      grid: { left: 60, right: 30, top: 25, bottom: 45 },
      xAxis: {
        type: "log",
        name: "持續遊玩時間中位數（分鐘，Log 尺度）",
        nameLocation: "middle",
        nameGap: 28,
        nameTextStyle: { color: "#94a3b8" },
        min: 1,
        axisLabel: { color: "#94a3b8" },
        splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
      },
      yAxis: {
        type: "value",
        name: "好評率 (%)",
        min: 0,
        max: 100,
        nameTextStyle: { color: "#94a3b8" },
        axisLabel: { color: "#94a3b8", formatter: "{value}%" },
        splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
      },
      series: [
        {
          type: "scatter",
          symbolSize: 6,
          data: pv.scatter,
          itemStyle: { color: "rgba(56, 189, 248, 0.55)" },
        },
      ],
    },
    true
  );
}

function renderGenreChart(slice) {
  const th = minReviewsThreshold;
  let list = slice.genres.slice(0, currentGenreLimit);
  if (currentGenreMetric === "ratio") {
    list = [...list].sort((a, b) => (a.ratio_box?.[2] ?? 0) - (b.ratio_box?.[2] ?? 0));
    charts.genre.setOption(
      {
        backgroundColor: "transparent",
        tooltip: {
          trigger: "item",
          formatter: (p) => {
            const d = p.data;
            const g = list[p.dataIndex];
            return `<strong>${g.genre}</strong> (n=${fmtNum(g.count_30)})<br/>Q3: ${d[4]}%<br/>中位數: ${d[3]}%<br/>Q1: ${d[2]}%`;
          },
        },
        grid: { left: 20, right: 30, top: 20, bottom: 35, containLabel: true },
        xAxis: {
          type: "value",
          min: 0,
          max: 100,
          axisLabel: { color: "#94a3b8", formatter: "{value}%" },
          splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
        },
        yAxis: {
          type: "category",
          data: list.map((g) => g.genre),
          axisLabel: { color: "#e2e8f0" },
          axisLine: { lineStyle: { color: "#334155" } },
        },
        series: [
          {
            type: "boxplot",
            data: list.map((g) => g.ratio_box),
            itemStyle: {
              color: "rgba(52, 211, 153, 0.25)",
              borderColor: "#34d399",
              borderWidth: 1.8,
            },
          },
        ],
      },
      true
    );
  } else if (currentGenreMetric === "playtime") {
    list = [...list]
      .filter((g) => g.playtime_box)
      .sort((a, b) => (a.playtime_box?.[2] ?? 0) - (b.playtime_box?.[2] ?? 0));
    charts.genre.setOption(
      {
        backgroundColor: "transparent",
        tooltip: {
          trigger: "item",
          formatter: (p) => {
            const d = p.data;
            const g = list[p.dataIndex];
            return `<strong>${g.genre}</strong> (n=${fmtNum(g.playtime_count)})<br/>Q3: ${fmtNum(d[4])} 分<br/>中位數: ${fmtNum(d[3])} 分<br/>Q1: ${fmtNum(d[2])} 分`;
          },
        },
        grid: { left: 20, right: 30, top: 20, bottom: 40, containLabel: true },
        xAxis: {
          type: "log",
          min: 1,
          name: "持續遊玩時間中位數（分鐘，Log 尺度）",
          nameLocation: "middle",
          nameGap: 25,
          nameTextStyle: { color: "#94a3b8" },
          axisLabel: { color: "#94a3b8" },
          splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
        },
        yAxis: {
          type: "category",
          data: list.map((g) => g.genre),
          axisLabel: { color: "#e2e8f0" },
          axisLine: { lineStyle: { color: "#334155" } },
        },
        series: [
          {
            type: "boxplot",
            data: list.map((g) => g.playtime_box),
            itemStyle: {
              color: "rgba(167, 139, 250, 0.25)",
              borderColor: "#a78bfa",
              borderWidth: 1.8,
            },
          },
        ],
      },
      true
    );
  } else {
    list = [...list].sort((a, b) => a.count_30 - b.count_30);
    const labelGe = `評論 ≥ ${th} 則遊戲數`;
    charts.genre.setOption(
      {
        backgroundColor: "transparent",
        tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
        legend: { data: [labelGe, "全體遊戲數"], textStyle: { color: "#cbd5e1" } },
        grid: { left: 20, right: 30, top: 35, bottom: 35, containLabel: true },
        xAxis: {
          type: "value",
          axisLabel: { color: "#94a3b8" },
          splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
        },
        yAxis: {
          type: "category",
          data: list.map((g) => g.genre),
          axisLabel: { color: "#e2e8f0" },
          axisLine: { lineStyle: { color: "#334155" } },
        },
        series: [
          { name: labelGe, type: "bar", data: list.map((g) => g.count_30), itemStyle: { color: "#38bdf8" } },
          { name: "全體遊戲數", type: "bar", data: list.map((g) => g.count_all), itemStyle: { color: "#475569" } },
        ],
      },
      true
    );
  }
}

function renderOwnersChart(slice) {
  const valid = slice.owners_extension.filter((o) => o.reviews_box != null);
  const rhoBadge = document.getElementById("owners-rho-badge");
  if (rhoBadge) {
    rhoBadge.textContent = `Spearman ρ = ${slice.owners_spearman_rho ?? "-"}`;
  }
  charts.owners.setOption(
    {
      backgroundColor: "transparent",
      tooltip: { trigger: "axis" },
      legend: { data: ["總評論數四分位 (Log)", "好評率中位數 (%)"], textStyle: { color: "#cbd5e1" } },
      grid: { left: 65, right: 60, top: 40, bottom: 70 },
      xAxis: {
        type: "category",
        data: valid.map((o) => o.bracket),
        axisLabel: { color: "#94a3b8", rotate: 28, fontSize: 11 },
        axisLine: { lineStyle: { color: "#334155" } },
      },
      yAxis: [
        {
          type: "log",
          name: "總評論數 (Log)",
          min: 1,
          nameTextStyle: { color: "#38bdf8" },
          axisLabel: { color: "#94a3b8" },
          splitLine: { lineStyle: { color: "#334155", type: "dashed" } },
        },
        {
          type: "value",
          name: "好評率中位數 (%)",
          min: 0,
          max: 100,
          nameTextStyle: { color: "#fbbf24" },
          axisLabel: { color: "#fbbf24", formatter: "{value}%" },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: "總評論數四分位 (Log)",
          type: "boxplot",
          yAxisIndex: 0,
          data: valid.map((o) => o.reviews_box),
          itemStyle: {
            color: "rgba(56, 189, 248, 0.25)",
            borderColor: "#38bdf8",
            borderWidth: 1.5,
          },
        },
        {
          name: "好評率中位數 (%)",
          type: "line",
          yAxisIndex: 1,
          data: valid.map((o) => o.ratio_median),
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: "#fbbf24" },
          lineStyle: { width: 2.5 },
        },
      ],
    },
    true
  );
}

function renderAll() {
  const slice = getSlice();
  renderKPIs(slice);
  renderYearChart(slice);
  renderReviewsChart(slice);
  renderRatioChart(slice);
  renderScatterChart(slice);
  renderGenreChart(slice);
  renderOwnersChart(slice);
}

function bindEvents() {
  document.getElementById("year-start").addEventListener("change", (e) => {
    currentYearStart = Number(e.target.value);
    renderYearChart(getSlice());
  });

  document.querySelectorAll("#ratio-mode .btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#ratio-mode .btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentRatioMode = btn.dataset.mode;
      renderRatioChart(getSlice());
    });
  });

  document.querySelectorAll("#genre-metric .btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#genre-metric .btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentGenreMetric = btn.dataset.metric;
      renderGenreChart(getSlice());
    });
  });

  document.getElementById("genre-limit").addEventListener("change", (e) => {
    currentGenreLimit = Number(e.target.value);
    renderGenreChart(getSlice());
  });
}

async function boot() {
  initCharts();
  bindEvents();
  const res = await fetch("dashboard_data.json");
  if (!res.ok) {
    throw new Error(`無法載入 dashboard_data.json: ${res.status}`);
  }
  dashboardData = await res.json();
  initDynamicMetaAndControls();
  renderAll();
}

boot().catch((err) => {
  console.error(err);
  alert("載入儀表板資料失敗，請確認已透過網頁伺服器開啟並執行 scripts/export_dashboard_data.py 產生 docs/dashboard_data.json。");
});
