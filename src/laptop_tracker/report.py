"""Static HTML dashboard generator for GitHub Pages (docs/index.html)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>US Laptop Price Tracker</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <style>
    :root {
      --bg: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --green: #10b981;
      --red: #f43f5e;
      --amber: #f59e0b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    .container { max-width: 1180px; margin: 0 auto; padding: 28px 20px 48px; }
    header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 12px; margin-bottom: 24px; }
    h1 { margin: 0; font-size: 1.8rem; letter-spacing: -0.02em; }
    .subtitle { color: var(--muted); font-size: 0.92rem; margin-top: 4px; }
    .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 24px; }
    .stat-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
    }
    .stat-label { color: var(--muted); font-size: 0.82rem; text-transform: uppercase; letter-spacing: 0.05em; }
    .stat-value { font-size: 1.6rem; font-weight: 700; margin-top: 4px; }
    .filters { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
    .pill {
      background: var(--card);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 6px 14px;
      font-size: 0.86rem;
      cursor: pointer;
    }
    .pill.active { background: var(--accent); color: #0f172a; border-color: var(--accent); font-weight: 600; }
    .panel {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
      margin-bottom: 24px;
    }
    table { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
    th, td { padding: 13px 14px; text-align: left; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; background: rgba(15,23,42,0.45); }
    tr:last-child td { border-bottom: none; }
    tr:hover td { background: rgba(56,189,248,0.06); }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
    .specs { color: var(--muted); font-size: 0.8rem; margin-top: 2px; }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 600;
    }
    .badge-retailer { background: rgba(56,189,248,0.15); color: var(--accent); text-transform: uppercase; }
    .badge-deal { background: rgba(16,185,129,0.2); color: var(--green); }
    .badge-oos { background: rgba(244,63,94,0.2); color: var(--red); }
    .badge-warn { background: rgba(245,158,11,0.2); color: var(--amber); }
    .price { font-weight: 700; font-size: 1rem; }
    .delta-down { color: var(--green); font-size: 0.82rem; }
    .delta-up { color: var(--red); font-size: 0.82rem; }
    .chart-box { padding: 20px; }
    .chart-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
    .chart-title { font-weight: 600; }
    select {
      background: var(--bg);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 10px;
    }
    @media (max-width: 760px) {
      .hide-sm { display: none; }
    }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1>US Laptop Price Tracker</h1>
        <div class="subtitle">Best Buy • Amazon US • B&amp;H • Newegg • Micro Center</div>
      </div>
      <div class="subtitle" id="updated-at"></div>
    </header>

    <section class="stats" id="stats"></section>

    <div class="filters" id="filters"></div>

    <section class="panel">
      <table>
        <thead>
          <tr>
            <th>Laptop</th>
            <th>Retailer</th>
            <th>Current</th>
            <th class="hide-sm">Target</th>
            <th class="hide-sm">All-Time Low</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody id="table-body"></tbody>
      </table>
    </section>

    <section class="panel chart-box">
      <div class="chart-header">
        <div class="chart-title">Price History</div>
        <select id="chart-select"></select>
      </div>
      <canvas id="priceChart" height="95"></canvas>
    </section>
  </div>

  <script>
    const DATA = __PAYLOAD_JSON__;
    const fmt = (n) => (n === null || n === undefined) ? "—" : "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    document.getElementById("updated-at").textContent = "Last updated: " + (DATA.updated_at || "Not yet run");

    const items = DATA.items || [];
    const trackedCount = items.length;
    const dealsCount = items.filter((i) => i.hit_target).length;
    const pricedCount = items.filter((i) => i.current_price !== null).length;
    const retailers = ["all", ...Array.from(new Set(items.map((i) => i.retailer)))];

    document.getElementById("stats").innerHTML = `
      <div class="stat-card"><div class="stat-label">Tracked Laptops</div><div class="stat-value">${trackedCount}</div></div>
      <div class="stat-card"><div class="stat-label">At / Below Target</div><div class="stat-value" style="color: var(--green)">${dealsCount}</div></div>
      <div class="stat-card"><div class="stat-label">Live Prices</div><div class="stat-value">${pricedCount} / ${trackedCount}</div></div>
    `;

    let activeRetailer = "all";
    const filtersEl = document.getElementById("filters");
    function renderFilters() {
      filtersEl.innerHTML = retailers.map((r) => `
        <button class="pill ${r === activeRetailer ? "active" : ""}" data-r="${r}">
          ${r === "all" ? "All Retailers" : r.toUpperCase()}
        </button>
      `).join("");
      filtersEl.querySelectorAll("button").forEach((btn) => {
        btn.addEventListener("click", () => {
          activeRetailer = btn.dataset.r;
          renderFilters();
          renderTable();
        });
      });
    }

    function renderTable() {
      const filtered = activeRetailer === "all" ? items : items.filter((i) => i.retailer === activeRetailer);
      const tbody = document.getElementById("table-body");
      tbody.innerHTML = filtered.map((item) => {
        let deltaHtml = "";
        if (item.change_amount !== null && item.change_amount !== 0) {
          const cls = item.change_amount < 0 ? "delta-down" : "delta-up";
          const sign = item.change_amount > 0 ? "+" : "";
          deltaHtml = `<div class="${cls}">${sign}${fmt(item.change_amount)} (${sign}${item.change_percent}%)</div>`;
        }
        let status = `<span class="badge badge-warn">Tracking</span>`;
        if (item.error && item.current_price === null) {
          status = `<span class="badge badge-oos">Fetch Error</span>`;
        } else if (item.in_stock === false) {
          status = `<span class="badge badge-oos">Out of Stock</span>`;
        } else if (item.hit_target) {
          status = `<span class="badge badge-deal">Target Hit</span>`;
        }
        const catBadge = item.category ? `<span class="badge badge-warn" style="margin-right:6px;">${item.category}</span>` : "";
        const cpHtml = item.cp_note ? `<div class="specs" style="color: #34d399;">★ ${item.cp_note}</div>` : "";
        return `
          <tr>
            <td>
              ${catBadge}<a href="${item.url}" target="_blank" rel="noopener noreferrer">${item.name}</a>
              <div class="specs">${item.specs || ""}</div>
              ${cpHtml}
            </td>
            <td><span class="badge badge-retailer">${item.retailer}</span></td>
            <td><div class="price">${fmt(item.current_price)}</div>${deltaHtml}</td>
            <td class="hide-sm">${fmt(item.target_price)}</td>
            <td class="hide-sm">${fmt(item.min_price)}</td>
            <td>${status}</td>
          </tr>
        `;
      }).join("");
    }

    const selectEl = document.getElementById("chart-select");
    selectEl.innerHTML = items.map((item) => `<option value="${item.id}">${item.name} (${item.retailer.toUpperCase()})</option>`).join("");

    let chartInstance = null;
    function renderChart(itemId) {
      const item = items.find((i) => i.id === itemId) || items[0];
      if (!item || typeof Chart === "undefined") return;
      const labels = (item.history || []).map((p) => p.timestamp.slice(0, 16).replace("T", " "));
      const values = (item.history || []).map((p) => p.price);
      const targetLine = labels.map(() => item.target_price);

      if (chartInstance) chartInstance.destroy();
      const ctx = document.getElementById("priceChart").getContext("2d");
      chartInstance = new Chart(ctx, {
        type: "line",
        data: {
          labels,
          datasets: [
            {
              label: "Price (USD)",
              data: values,
              borderColor: "#38bdf8",
              backgroundColor: "rgba(56,189,248,0.15)",
              fill: true,
              tension: 0.25,
            },
            {
              label: "Target Price",
              data: targetLine,
              borderColor: "#10b981",
              borderDash: [6, 6],
              pointRadius: 0,
              fill: false,
            },
          ],
        },
        options: {
          responsive: true,
          plugins: { legend: { labels: { color: "#cbd5e1" } } },
          scales: {
            x: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.1)" } },
            y: { ticks: { color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.1)" } },
          },
        },
      });
    }

    selectEl.addEventListener("change", (e) => renderChart(e.target.value));
    renderFilters();
    renderTable();
    if (items.length > 0) renderChart(items[0].id);
  </script>
</body>
</html>
"""


def generate_html_report(snapshot: dict[str, Any], output_path: Path) -> Path:
    """Render standalone HTML dashboard into docs/index.html."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload_json = json.dumps(snapshot, ensure_ascii=False).replace("</script>", "<\\/script>")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_json)
    output_path.write_text(html, encoding="utf-8")
    return output_path
