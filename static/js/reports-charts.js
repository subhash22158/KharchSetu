/* Graph report: three pie charts + amount histogram, from the signed-in user's filtered ledger rows. */
window.addEventListener("load", function () {
  var holder = document.getElementById("report-data");
  if (!holder) return;
  if (!window.Chart) { var fb = document.getElementById("chartFallback"); if (fb) fb.hidden = false; return; }
  var D = JSON.parse(holder.textContent);
  var PALETTE = ["#19b67a", "#3b82f6", "#f59e0b", "#ef4444", "#a78bfa", "#14b8a6", "#f472b6", "#94a3b8", "#fb923c", "#22d3ee"];
  var money = function (v) { return "₹" + Number(v).toLocaleString("en-IN"); };
  Chart.defaults.color = "#9fb1c5";
  Chart.defaults.borderColor = "rgba(255,255,255,.08)";
  Chart.defaults.font.family = "Inter, 'Segoe UI', system-ui, sans-serif";

  function pie(id, block, emptyText) {
    var el = document.getElementById(id); if (!el) return;
    if (!block.values.length) { el.parentNode.innerHTML = '<div class="empty">' + emptyText + "</div>"; return; }
    var total = block.values.reduce(function (a, b) { return a + b; }, 0);
    new Chart(el, { type: "pie", data: { labels: block.labels, datasets: [{ data: block.values, backgroundColor: PALETTE, borderColor: "rgba(5,15,31,.8)", borderWidth: 2 }] },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } },
        tooltip: { callbacks: { label: function (c) { return c.label + ": " + money(c.parsed) + " (" + (c.parsed / total * 100).toFixed(1) + "%)"; } } } } } });
  }
  pie("pieIncome", D.income_sources, "No income in this selection.");
  pie("pieExpense", D.expense_categories, "No expenses in this selection.");
  pie("piePayment", D.payment_modes, "No transactions in this selection.");

  var h = document.getElementById("histogram");
  if (h) new Chart(h, { type: "bar", data: { labels: D.histogram.labels, datasets: [
      { label: "Income", data: D.histogram.income, backgroundColor: "#22c55e", borderRadius: 3, categoryPercentage: 1, barPercentage: .92 },
      { label: "Expense", data: D.histogram.expense, backgroundColor: "#ef4444", borderRadius: 3, categoryPercentage: 1, barPercentage: .92 }] },
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { position: "bottom", labels: { boxWidth: 12 } } },
      scales: { x: { title: { display: true, text: "Amount range" }, ticks: { maxRotation: 50, autoSkip: true } },
                y: { beginAtZero: true, title: { display: true, text: "Transactions" }, ticks: { precision: 0 } } } } });
});
