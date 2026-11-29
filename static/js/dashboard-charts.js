/* Renders dashboard charts from the server-provided JSON (user's own records only). */
(function () {
  var holder = document.getElementById("chart-data");
  if (!holder) return;
  if (!window.Chart) { var fb = document.getElementById("chartFallback"); if (fb) fb.hidden = false; return; }
  var D = JSON.parse(holder.textContent);
  var C = { income: "#22c55e", expense: "#ef4444", balance: "#3b82f6", warn: "#f59e0b" };
  var PALETTE = ["#19b67a", "#3b82f6", "#f59e0b", "#ef4444", "#a78bfa", "#14b8a6", "#f472b6", "#94a3b8", "#fb923c", "#22d3ee"];
  Chart.defaults.color = "#9fb1c5";
  Chart.defaults.borderColor = "rgba(255,255,255,.08)";
  Chart.defaults.font.family = "Inter, 'Segoe UI', system-ui, sans-serif";
  var base = { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } } };
  var money = function (v) { return "₹" + Number(v).toLocaleString("en-IN"); };
  var axes = { y: { beginAtZero: true, ticks: { callback: money } }, x: { ticks: { maxTicksLimit: 10, autoSkip: true } } };
  function opts(extra) { return Object.assign({}, base, { scales: axes }, extra || {}); }
  function make(id, cfg) { var el = document.getElementById(id); if (el) return new Chart(el, cfg); }

  make("chCompare", { type: "bar", data: { labels: D.labels, datasets: [
    { label: "Income", data: D.income, backgroundColor: C.income, borderRadius: 4 },
    { label: "Expense", data: D.expense, backgroundColor: C.expense, borderRadius: 4 }] }, options: opts() });
  make("chSavings", { type: "line", data: { labels: D.labels, datasets: [
    { label: "Savings", data: D.savings, borderColor: C.balance, backgroundColor: "rgba(59,130,246,.15)", fill: true, tension: .35, pointRadius: 2 }] },
    options: Object.assign(opts(), { scales: { y: { ticks: { callback: money } }, x: axes.x } }) });
  var single = Object.assign(opts(), { plugins: { legend: { display: false } } });
  make("chIncome", { type: "bar", data: { labels: D.labels, datasets: [
    { label: "Income (" + D.group + ")", data: D.income, backgroundColor: C.income, borderRadius: 5, maxBarThickness: 46 }] }, options: single });
  make("chExpense", { type: "bar", data: { labels: D.labels, datasets: [
    { label: "Expense (" + D.group + ")", data: D.expense, backgroundColor: C.expense, borderRadius: 5, maxBarThickness: 46 }] }, options: single });

  function ring(id, block, empty) {
    var el = document.getElementById(id); if (!el) return;
    if (!block.values.length) { el.parentNode.innerHTML = '<div class="empty">' + empty + "</div>"; return; }
    new Chart(el, { type: "doughnut", data: { labels: block.labels, datasets: [{ data: block.values, backgroundColor: PALETTE, borderWidth: 0 }] },
      options: Object.assign({}, base, { cutout: "62%", plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } },
        tooltip: { callbacks: { label: function (c) { return c.label + ": " + money(c.parsed); } } } } }) });
  }
  ring("chCategory", D.categories, "No expenses in this range.");
  ring("chPayment", D.payment_modes, "No expenses in this range.");

  var bEl = document.getElementById("chBudget");
  if (bEl) {
    if (!D.budget.length) { bEl.parentNode.hidden = true; var be = document.getElementById("budgetEmpty"); if (be) be.hidden = false; }
    else make("chBudget", { type: "bar", data: { labels: D.budget.map(function (b) { return b.label; }), datasets: [
      { label: "Budget", data: D.budget.map(function (b) { return b.budget; }), backgroundColor: "rgba(59,130,246,.55)", borderRadius: 4 },
      { label: "Spent", data: D.budget.map(function (b) { return b.spent; }), backgroundColor: D.budget.map(function (b) { return b.percent >= 100 ? C.expense : (b.percent >= 80 ? C.warn : C.income); }), borderRadius: 4 }] },
      options: opts({ indexAxis: "y", scales: { x: { beginAtZero: true, ticks: { callback: money } } } }) });
  }
})();
