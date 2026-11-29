from calendar import monthrange
from collections import OrderedDict, defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone

from budget.models import Budget
from expenses.models import Expense
from income.models import Income
from ledger.models import Ledger

ZERO = Decimal("0")

# key -> (label, days).  "custom" is handled separately.
RANGES = OrderedDict([
    ("7d", ("7 days", 7)),
    ("30d", ("30 days", 30)),
    ("3m", ("3 months", 92)),
    ("6m", ("6 months", 183)),
    ("1y", ("1 year", 365)),
])


def _parse_date(value):
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def resolve_range(request, today, earliest=None):
    """Return (key, start, end) from the query string; falls back to 30 days."""
    key = request.GET.get("range", "30d")
    if key == "all":
        return "all", min(earliest or today, today), today
    if key == "custom":
        start, end = _parse_date(request.GET.get("from")), _parse_date(request.GET.get("to"))
        if start and end:
            if start > end:
                start, end = end, start
            return "custom", start, end
        key = "30d"
    if key not in RANGES:
        key = "30d"
    return key, today - timedelta(days=RANGES[key][1] - 1), today


GROUPS = OrderedDict([("day", "Daily"), ("week", "Weekly"), ("month", "Monthly"), ("year", "Yearly")])
MAX_BUCKETS = 120


def _bucket_start(d, mode):
    if mode == "week":
        return d - timedelta(days=d.weekday())  # Monday
    if mode == "month":
        return d.replace(day=1)
    if mode == "year":
        return d.replace(month=1, day=1)
    return d


def _next_bucket(d, mode):
    if mode == "day":
        return d + timedelta(days=1)
    if mode == "week":
        return d + timedelta(days=7)
    if mode == "month":
        return date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return date(d.year + 1, 1, 1)


def _label(d, mode):
    if mode == "day":
        return d.strftime("%d %b")
    if mode == "week":
        return "Wk " + d.strftime("%d %b")
    if mode == "month":
        return d.strftime("%b %Y")
    return str(d.year)


def pick_group(requested, start, end):
    """Use the requested grouping if valid; otherwise choose one that suits the span.
    Falls back to a coarser grouping when it would produce too many bars."""
    span = (end - start).days + 1
    mode = requested if requested in GROUPS else (
        "day" if span <= 31 else "week" if span <= 120 else "month"
    )
    order = list(GROUPS)
    while mode != "year" and len(_buckets(start, end, mode)) > MAX_BUCKETS:
        mode = order[order.index(mode) + 1]
    return mode


def _buckets(start, end, mode):
    keys, d = [], _bucket_start(start, mode)
    while d <= end:
        keys.append((d, _label(d, mode)))
        d = _next_bucket(d, mode)
    return keys


def _series(rows, mode, keys):
    totals = defaultdict(lambda: ZERO)
    for day, amount in rows:
        totals[_bucket_start(day, mode)] += amount
    return [totals[k] for k, _ in keys]


def _stats(values):
    nums = [float(v) for v in values]
    total = sum(nums)
    return {
        "total": round(total, 2),
        "average": round(total / len(nums), 2) if nums else 0,
        "highest": round(max(nums), 2) if nums else 0,
    }


@login_required
def dashboard_home(request):
    user = request.user
    today = timezone.localdate()
    incomes = Income.objects.filter(user=user)
    expenses = Expense.objects.filter(user=user)

    first_dates = [d for d in (
        incomes.order_by("date").values_list("date", flat=True).first(),
        expenses.order_by("date").values_list("date", flat=True).first(),
    ) if d]
    range_key, start, end = resolve_range(request, today, min(first_dates) if first_dates else None)

    # ----- all-time balance & this-month figures -----
    all_income = incomes.aggregate(t=Sum("amount"))["t"] or ZERO
    all_expense = expenses.aggregate(t=Sum("amount"))["t"] or ZERO
    month_start = today.replace(day=1)
    month_end = today.replace(day=monthrange(today.year, today.month)[1])
    month_income = incomes.filter(date__range=(month_start, month_end)).aggregate(t=Sum("amount"))["t"] or ZERO
    month_expense = expenses.filter(date__range=(month_start, month_end)).aggregate(t=Sum("amount"))["t"] or ZERO

    # ----- selected range -----
    r_income = incomes.filter(date__range=(start, end))
    r_expense = expenses.filter(date__range=(start, end))
    range_income = r_income.aggregate(t=Sum("amount"))["t"] or ZERO
    range_expense = r_expense.aggregate(t=Sum("amount"))["t"] or ZERO

    mode = pick_group(request.GET.get("group"), start, end)
    keys = _buckets(start, end, mode)
    inc_series = _series(r_income.values_list("date", "amount"), mode, keys)
    exp_series = _series(r_expense.values_list("date", "amount"), mode, keys)
    savings_series = [i - e for i, e in zip(inc_series, exp_series)]

    categories = list(
        r_expense.values("category").annotate(total=Sum("amount")).order_by("-total")[:10]
    )
    payment_modes = list(
        r_expense.values("payment_mode").annotate(total=Sum("amount")).order_by("-total")
    )

    # ----- budget for the current month (own records only) -----
    budgets = list(Budget.objects.filter(user=user, month=month_start))
    spent_by_cat = {
        row["category"]: row["total"] or ZERO
        for row in expenses.filter(date__range=(month_start, month_end))
        .values("category").annotate(total=Sum("amount"))
    }
    overall = next((b for b in budgets if not b.category), None)
    budget_rows = []
    for b in budgets:
        spent = month_expense if not b.category else spent_by_cat.get(b.category, ZERO)
        pct = float(spent / b.amount * 100) if b.amount else 0.0
        budget_rows.append({
            "label": b.category or "Overall",
            "budget": float(b.amount),
            "spent": float(spent),
            "percent": round(pct, 1),
        })
    budget_percent = next((r["percent"] for r in budget_rows if r["label"] == "Overall"), 0)
    threshold = getattr(overall, "alert_threshold", 80) if overall else 80
    budget_state = "none"
    if overall:
        budget_state = "over" if budget_percent >= 100 else ("warn" if budget_percent >= threshold else "ok")

    # Query string that keeps the selected range when only the grouping changes.
    if range_key == "custom":
        base_qs = f"range=custom&from={start.isoformat()}&to={end.isoformat()}"
    else:
        base_qs = f"range={range_key}"

    chart_data = {
        "labels": [label for _, label in keys],
        "income": [float(v) for v in inc_series],
        "expense": [float(v) for v in exp_series],
        "savings": [float(v) for v in savings_series],
        "group": GROUPS[mode],
        "income_stats": _stats(inc_series),
        "expense_stats": _stats(exp_series),
        "categories": {
            "labels": [row["category"] or "Other" for row in categories],
            "values": [float(row["total"] or 0) for row in categories],
        },
        "payment_modes": {
            "labels": [row["payment_mode"] or "Other" for row in payment_modes],
            "values": [float(row["total"] or 0) for row in payment_modes],
        },
        "budget": budget_rows,
    }

    return render(request, "dashboard/dashboard.html", {
        "ranges": [(k, v[0]) for k, v in RANGES.items()] + [("all", "All time")],
        "groups": list(GROUPS.items()),
        "group_key": mode,
        "base_qs": base_qs,
        "income_stats": chart_data["income_stats"],
        "expense_stats": chart_data["expense_stats"],
        "range_key": range_key,
        "range_start": start,
        "range_end": end,
        "has_data": bool(all_income or all_expense),
        "has_range_data": bool(range_income or range_expense),
        "all_income": all_income,
        "all_expense": all_expense,
        "current_balance": all_income - all_expense,
        "range_income": range_income,
        "range_expense": range_expense,
        "month_savings": month_income - month_expense,
        "month_expense": month_expense,
        "overall_budget": overall,
        "budget_percent": min(budget_percent, 999),
        "budget_bar": min(budget_percent, 100),
        "budget_remaining": (overall.amount - month_expense) if overall else None,
        "budget_state": budget_state,
        "budget_threshold": threshold,
        "recent_transactions": Ledger.objects.filter(user=user).order_by("-date", "-created_at")[:8],
        "chart_data": chart_data,
    })


# ======================================================================
# GRAPH REPORT  (filter form -> pie charts + amount histogram)
# ======================================================================

def build_histogram(income_vals, expense_vals, bins):
    values = [float(v) for v in income_vals] + [float(v) for v in expense_vals]
    if not values:
        return {"labels": [], "income": [], "expense": []}
    lo, hi = min(values), max(values)
    if lo == hi:
        bins, width = 1, 1.0
    else:
        width = (hi - lo) / bins

    def count(vals):
        out = [0] * bins
        for v in vals:
            out[min(int((float(v) - lo) / width), bins - 1)] += 1
        return out

    labels = [f"₹{lo + i * width:,.0f}–{lo + (i + 1) * width:,.0f}" for i in range(bins)]
    return {"labels": labels, "income": count(income_vals), "expense": count(expense_vals)}


def _pie(rows, key):
    totals = defaultdict(lambda: ZERO)
    for row in rows:
        totals[(row[key] or "Other")] += row["amount"]
    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:10]
    return {"labels": [k for k, _ in ordered], "values": [float(v) for _, v in ordered]}


@login_required
def reports(request):
    user = request.user
    qs = Ledger.objects.filter(user=user)  # never another user's rows

    date_from = _parse_date(request.GET.get("date_from"))
    date_to = _parse_date(request.GET.get("date_to"))
    if date_from and date_to and date_from > date_to:
        date_from, date_to = date_to, date_from
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)

    tx_type = request.GET.get("transaction_type", "")
    if tx_type in ("Income", "Expense"):
        qs = qs.filter(transaction_type=tx_type)
    else:
        tx_type = ""

    payment_mode = request.GET.get("payment_mode", "").strip()
    if payment_mode:
        qs = qs.filter(payment_mode=payment_mode)
    category = request.GET.get("category", "").strip()
    if category:
        qs = qs.filter(category__iexact=category)

    try:
        bins = max(4, min(20, int(request.GET.get("bins", 8))))
    except ValueError:
        bins = 8

    rows = list(qs.values("transaction_type", "amount", "category", "income_type", "payment_mode"))
    income_rows = [r for r in rows if r["transaction_type"] == "Income"]
    expense_rows = [r for r in rows if r["transaction_type"] == "Expense"]
    total_income = sum((r["amount"] for r in income_rows), ZERO)
    total_expense = sum((r["amount"] for r in expense_rows), ZERO)

    data = {
        "income_sources": _pie(income_rows, "income_type"),
        "expense_categories": _pie(expense_rows, "category"),
        "payment_modes": _pie(rows, "payment_mode"),
        "histogram": build_histogram(
            [r["amount"] for r in income_rows], [r["amount"] for r in expense_rows], bins
        ),
    }

    filter_qs = request.GET.urlencode()
    categories = (
        Ledger.objects.filter(user=user).exclude(category="")
        .values_list("category", flat=True).distinct().order_by("category")
    )
    return render(request, "dashboard/reports.html", {
        "has_rows": bool(rows),
        "count": len(rows),
        "total_income": total_income,
        "total_expense": total_expense,
        "net": total_income - total_expense,
        "average": (sum((r["amount"] for r in rows), ZERO) / len(rows)) if rows else ZERO,
        "data": data,
        "filters": {
            "date_from": date_from.isoformat() if date_from else "",
            "date_to": date_to.isoformat() if date_to else "",
            "transaction_type": tx_type,
            "payment_mode": payment_mode,
            "category": category,
            "bins": bins,
        },
        "categories": categories,
        "payment_modes": [m for m, _ in Ledger.PAYMENT_MODES],
        "filter_qs": filter_qs,
        "generated": timezone.localtime(),
    })
