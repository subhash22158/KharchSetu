from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from django.db.models import Sum, Q
from django.http import HttpResponse
from django.contrib.staticfiles import finders
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    KeepTogether,
)
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from .models import Ledger
# =====================================================
# LEDGER HOME + SEARCH + FILTER
# =====================================================
@login_required
def ledger_home(request):
    all_transactions = Ledger.objects.filter(
        user=request.user
    ).order_by("-date", "-created_at")
    search = request.GET.get(
        "search",
        ""
    ).strip()
    transactions = all_transactions
    # ---------------------------------
    # SMART SEARCH
    # ---------------------------------
    if search:
        search_query = (
            Q(description__icontains=search)
            | Q(category__icontains=search)
            | Q(income_type__icontains=search)
            | Q(payment_app__icontains=search)
            | Q(transaction_id__icontains=search)
            | Q(payment_mode__icontains=search)
            | Q(transaction_type__icontains=search)
        )
        try:
            search_amount = float(search)
            search_query |= Q(
                amount=search_amount
            )
        except (ValueError, TypeError):
            pass
        transactions = transactions.filter(
            search_query
        )
    # ---------------------------------
    # INCOME / EXPENSE FILTER
    # ---------------------------------
    transaction_type = request.GET.get(
        "transaction_type",
        ""
    ).strip()
    if transaction_type in [
        "Income",
        "Expense"
    ]:
        transactions = transactions.filter(
            transaction_type=transaction_type
        )
    # ---------------------------------
    # PAYMENT MODE FILTER
    # ---------------------------------
    payment_mode = request.GET.get(
        "payment_mode",
        ""
    ).strip()
    if payment_mode:
        transactions = transactions.filter(
            payment_mode=payment_mode
        )
    # ---------------------------------
    # DATE FROM
    # ---------------------------------
    date_from = request.GET.get(
        "date_from",
        ""
    ).strip()
    if date_from and not _safe_date(date_from):
        date_from = ""  # ignore malformed dates instead of crashing
    if date_from:
        transactions = transactions.filter(
            date__gte=date_from
        )
    # ---------------------------------
    # DATE TO
    # ---------------------------------
    date_to = request.GET.get(
        "date_to",
        ""
    ).strip()
    if date_to and not _safe_date(date_to):
        date_to = ""
    if date_to:
        transactions = transactions.filter(
            date__lte=date_to
        )

    category = request.GET.get("category", "").strip()
    if category:
        transactions = transactions.filter(category__iexact=category)

    min_amount = request.GET.get("min_amount", "").strip()
    if min_amount:
        try:
            transactions = transactions.filter(amount__gte=float(min_amount))
        except (ValueError, TypeError):
            min_amount = ""

    max_amount = request.GET.get("max_amount", "").strip()
    if max_amount:
        try:
            transactions = transactions.filter(amount__lte=float(max_amount))
        except (ValueError, TypeError):
            max_amount = ""

    sort = request.GET.get("sort", "newest").strip()
    sort_map = {
        "newest": ("-date", "-created_at"),
        "oldest": ("date", "created_at"),
        "highest": ("-amount", "-date"),
        "lowest": ("amount", "date"),
    }
    transactions = transactions.order_by(*sort_map.get(sort, sort_map["newest"]))
    # ---------------------------------
    # TOTAL INCOME
    # ---------------------------------
    total_income = (
        all_transactions
        .filter(
            transaction_type="Income"
        )
        .aggregate(
            total=Sum("amount")
        )["total"] or 0
    )
    # ---------------------------------
    # TOTAL EXPENSE
    # ---------------------------------
    total_expense = (
        all_transactions
        .filter(
            transaction_type="Expense"
        )
        .aggregate(
            total=Sum("amount")
        )["total"] or 0
    )
    # ---------------------------------
    # CURRENT BALANCE
    # ---------------------------------
    balance = (
        total_income
        - total_expense
    )
    # ---------------------------------
    # SEARCH SUGGESTIONS
    # ---------------------------------
    suggestion_values = set()
    for transaction in all_transactions:
        if transaction.category:
            suggestion_values.add(
                transaction.category
            )
        if transaction.income_type:
            suggestion_values.add(
                transaction.income_type
            )
        if transaction.payment_mode:
            suggestion_values.add(
                transaction.payment_mode
            )
        if transaction.payment_app:
            suggestion_values.add(
                transaction.payment_app
            )
        if transaction.transaction_id:
            suggestion_values.add(
                transaction.transaction_id
            )
        if transaction.description:
            suggestion_values.add(
                transaction.description
            )
        if transaction.amount is not None:
            suggestion_values.add(
                str(transaction.amount)
            )
    suggestions = sorted(
        suggestion_values,
        key=lambda value: value.lower()
    )
    # ---------------------------------
    # PAGE
    # ---------------------------------
    return render(
        request,
        "ledger/ledger.html",
        {
            "transactions": transactions,
            "total_income": total_income,
            "total_expense": total_expense,
            "balance": balance,
            "search": search,
            "transaction_type": transaction_type,
            "payment_mode": payment_mode,
            "date_from": date_from,
            "date_to": date_to,
            "category": category,
            "min_amount": min_amount,
            "max_amount": max_amount,
            "sort": sort,
            "suggestions": suggestions,
        }
    )
# =====================================================
# TRANSACTION DETAIL
# =====================================================
@login_required
def transaction_detail(
    request,
    transaction_id
):
    transaction = get_object_or_404(
        Ledger,
        id=transaction_id,
        user=request.user
    )
    return render(
        request,
        "ledger/transaction_detail.html",
        {
            "transaction": transaction
        }
    )

def _safe_date(value):
    from datetime import date as _date
    try:
        return _date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def filtered_report_transactions(request):
    qs = Ledger.objects.filter(user=request.user)
    search = request.GET.get("search", "").strip()
    if search:
        query = (Q(description__icontains=search) | Q(category__icontains=search) | Q(income_type__icontains=search) | Q(payment_app__icontains=search) | Q(transaction_id__icontains=search) | Q(payment_mode__icontains=search) | Q(transaction_type__icontains=search))
        try:
            query |= Q(amount=float(search))
        except (ValueError, TypeError):
            pass
        qs = qs.filter(query)
    transaction_type = request.GET.get("transaction_type", "").strip()
    if transaction_type in ["Income", "Expense"]:
        qs = qs.filter(transaction_type=transaction_type)
    payment_mode = request.GET.get("payment_mode", "").strip()
    if payment_mode:
        qs = qs.filter(payment_mode=payment_mode)
    # Invalid dates are ignored instead of raising a ValidationError (HTTP 500).
    date_from = _safe_date(request.GET.get("date_from", ""))
    if date_from:
        qs = qs.filter(date__gte=date_from)
    date_to = _safe_date(request.GET.get("date_to", ""))
    if date_to:
        qs = qs.filter(date__lte=date_to)
    category = request.GET.get("category", "").strip()
    if category:
        qs = qs.filter(category__iexact=category)
    min_amount = request.GET.get("min_amount", "").strip()
    if min_amount:
        try: qs = qs.filter(amount__gte=float(min_amount))
        except (ValueError, TypeError): pass
    max_amount = request.GET.get("max_amount", "").strip()
    if max_amount:
        try: qs = qs.filter(amount__lte=float(max_amount))
        except (ValueError, TypeError): pass
    return qs.order_by("-date", "-created_at")

# =====================================================
# PDF REPORT
# =====================================================
@login_required
def download_pdf_report(request):
    transactions = filtered_report_transactions(request)
    # ---------------------------------
    # TOTALS
    # ---------------------------------
    total_income = (
        transactions
        .filter(
            transaction_type="Income"
        )
        .aggregate(
            total=Sum("amount")
        )["total"] or 0
    )
    total_expense = (
        transactions
        .filter(
            transaction_type="Expense"
        )
        .aggregate(
            total=Sum("amount")
        )["total"] or 0
    )
    balance = (
        total_income
        - total_expense
    )
    # ---------------------------------
    # RESPONSE
    # ---------------------------------
    response = HttpResponse(
        content_type="application/pdf"
    )
    response[
        "Content-Disposition"
    ] = (
        'attachment; '
        'filename="KharchSetu_Financial_Report.pdf"'
    )
    # ---------------------------------
    # DOCUMENT
    # ---------------------------------
    document = SimpleDocTemplate(
        response,
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="KharchSetu Financial Report",
        author="KharchSetu - Developed by Subhash",
        subject="Personal Finance Report",
    )
    # ---------------------------------
    # COLORS
    # ---------------------------------
    NAVY = colors.HexColor("#081B33")
    NAVY_2 = colors.HexColor("#0D3557")
    GREEN = colors.HexColor("#13804B")
    RED = colors.HexColor("#C43226")
    BLUE = colors.HexColor("#2563EB")
    LIGHT_BLUE = colors.HexColor("#EAF4FF")
    LIGHT_GREEN = colors.HexColor("#EAF8F1")
    LIGHT_RED = colors.HexColor("#FFF0EE")
    LIGHT_GREY = colors.HexColor("#F4F7FA")
    BORDER = colors.HexColor("#D9E1EA")
    TEXT = colors.HexColor("#344054")
    MUTED = colors.HexColor("#667085")
    WHITE = colors.white
    # ---------------------------------
    # STYLES
    # ---------------------------------
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KS_Title",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=25,
        alignment=TA_LEFT,
        textColor=NAVY,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "KS_Subtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        alignment=TA_LEFT,
        textColor=MUTED,
    )
    report_title_style = ParagraphStyle(
        "KS_ReportTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        alignment=TA_LEFT,
        textColor=NAVY,
        spaceBefore=3,
        spaceAfter=7,
    )
    section_style = ParagraphStyle(
        "KS_Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        alignment=TA_LEFT,
        textColor=NAVY,
        spaceBefore=10,
        spaceAfter=7,
    )
    normal_style = ParagraphStyle(
        "KS_Normal",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        textColor=TEXT,
    )
    small_style = ParagraphStyle(
        "KS_Small",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        textColor=MUTED,
    )
    table_header_style = ParagraphStyle(
        "KS_TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.3,
        leading=9,
        textColor=WHITE,
        alignment=TA_LEFT,
    )
    income_style = ParagraphStyle(
        "KS_Income",
        parent=normal_style,
        fontName="Helvetica-Bold",
        textColor=GREEN,
    )
    expense_style = ParagraphStyle(
        "KS_Expense",
        parent=normal_style,
        fontName="Helvetica-Bold",
        textColor=RED,
    )
    summary_label_style = ParagraphStyle(
        "KS_SummaryLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9,
        textColor=MUTED,
        alignment=TA_LEFT,
    )
    summary_value_style = ParagraphStyle(
        "KS_SummaryValue",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=16,
        textColor=NAVY,
        alignment=TA_LEFT,
    )
    footer_style = ParagraphStyle(
        "KS_Footer",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10,
        alignment=TA_CENTER,
        textColor=MUTED,
    )
    # ---------------------------------
    # STORY
    # ---------------------------------
    story = []
    # ---------------------------------
    # LOGO
    # ---------------------------------
    logo_path = finders.find(
        "image/kharchsetu-logo.jpeg"
    )
    if logo_path:
        try:
            logo = Image(
                logo_path,
                width=18 * mm,
                height=18 * mm,
            )
            logo.hAlign = "LEFT"
            story.append(logo)
            story.append(
                Spacer(1, 3)
            )
        except Exception:
            pass
    # ---------------------------------
    # BRAND HEADER
    # ---------------------------------
    brand_header = Table(
        [
            [
                Paragraph(
                    "Kharch<span color='#43D7AD'>Setu</span>",
                    title_style
                ),
                Paragraph(
                    "Personal Finance Manager",
                    subtitle_style
                ),
            ]
        ],
        colWidths=[105 * mm, 70 * mm],
    )
    brand_header.setStyle(
        TableStyle([
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "TOP"
            ),
            (
                "ALIGN",
                (1, 0),
                (1, 0),
                "RIGHT"
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                2
            ),
        ])
    )
    story.append(brand_header)
    story.append(
        Spacer(1, 4)
    )
    story.append(
        Table(
            [[""]],
            colWidths=[175 * mm],
            rowHeights=[1.5 * mm],
            style=TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, -1),
                    colors.HexColor("#43D7AD")
                ),
            ])
        )
    )
    story.append(
        Spacer(1, 7)
    )
    # ---------------------------------
    # REPORT TITLE
    # ---------------------------------
    story.append(
        Paragraph(
            "FINANCIAL REPORT",
            report_title_style
        )
    )
    # ---------------------------------
    # USER INFORMATION
    # ---------------------------------
    profile = getattr(
        request.user,
        "userprofile",
        None
    )
    if profile:
        full_name = (
            profile.full_name
            or request.user.username
        )
        mobile = (
            profile.mobile
            or "Not available"
        )
    else:
        full_name = (
            request.user.get_full_name()
            or request.user.username
        )
        mobile = "Not available"
    email = (
        request.user.email
        or "Not available"
    )
    # ---------------------------------
    # USER INFORMATION TABLE
    # ---------------------------------
    user_data = [
        [
            Paragraph(
                "<b>Name</b>",
                normal_style
            ),
            Paragraph(
                str(full_name),
                normal_style
            ),
            Paragraph(
                "<b>Email</b>",
                normal_style
            ),
            Paragraph(
                str(email),
                normal_style
            ),
        ],
        [
            Paragraph(
                "<b>Mobile</b>",
                normal_style
            ),
            Paragraph(
                str(mobile),
                normal_style
            ),
            Paragraph(
                "<b>Username</b>",
                normal_style
            ),
            Paragraph(
                str(request.user.username),
                normal_style
            ),
        ],
    ]
    user_table = Table(
        user_data,
        colWidths=[
            25 * mm,
            65 * mm,
            28 * mm,
            57 * mm,
        ],
    )
    user_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (0, -1),
                LIGHT_GREY
            ),
            (
                "BACKGROUND",
                (2, 0),
                (2, -1),
                LIGHT_GREY
            ),
            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.6,
                BORDER
            ),
            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.4,
                BORDER
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
        ])
    )
    story.append(user_table)
    story.append(
        Spacer(1, 9)
    )
    # ---------------------------------
    # SUMMARY
    # ---------------------------------
    story.append(
        Paragraph(
            "Financial Summary",
            section_style
        )
    )
    def money(value):
        return f"₹{value:,.2f}"
    summary_data = [
        [
            Paragraph(
                "TOTAL INCOME",
                summary_label_style
            ),
            Paragraph(
                "TOTAL EXPENSES",
                summary_label_style
            ),
            Paragraph(
                "CURRENT BALANCE",
                summary_label_style
            ),
        ],
        [
            Paragraph(
                money(float(total_income)),
                ParagraphStyle(
                    "IncomeSummary",
                    parent=summary_value_style,
                    textColor=GREEN,
                )
            ),
            Paragraph(
                money(float(total_expense)),
                ParagraphStyle(
                    "ExpenseSummary",
                    parent=summary_value_style,
                    textColor=RED,
                )
            ),
            Paragraph(
                money(float(balance)),
                ParagraphStyle(
                    "BalanceSummary",
                    parent=summary_value_style,
                    textColor=BLUE,
                )
            ),
        ],
    ]
    summary_table = Table(
        summary_data,
        colWidths=[
            58 * mm,
            58 * mm,
            59 * mm,
    ])
    summary_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (0, -1),
                LIGHT_GREEN
            ),
            (
                "BACKGROUND",
                (1, 0),
                (1, -1),
                LIGHT_RED
            ),
            (
                "BACKGROUND",
                (2, 0),
                (2, -1),
                LIGHT_BLUE
            ),
            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.7,
                BORDER
            ),
            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.5,
                BORDER
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                8
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                8
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                7
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                7
            ),
        ])
    )
    story.append(summary_table)
    story.append(
        Spacer(1, 9)
    )
    # ---------------------------------
    # REPORT INFORMATION
    # ---------------------------------
    from django.utils import timezone
    generated_at = timezone.localtime().strftime(
        "%d/%m/%Y • %I:%M %p"
    )
    report_info = Table(
        [
            [
                Paragraph(
                    "<b>Report Date</b>",
                    normal_style
                ),
                Paragraph(
                    generated_at,
                    normal_style
                ),
                Paragraph(
                    "<b>Transactions</b>",
                    normal_style
                ),
                Paragraph(
                    str(transactions.count()),
                    normal_style
                ),
            ]
        ],
        colWidths=[
            30 * mm,
            65 * mm,
            35 * mm,
            45 * mm,
        ],
    )
    report_info.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (0, 0),
                LIGHT_GREY
            ),
            (
                "BACKGROUND",
                (2, 0),
                (2, 0),
                LIGHT_GREY
            ),
            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.5,
                BORDER
            ),
            (
                "INNERGRID",
                (0, 0),
                (-1, -1),
                0.4,
                BORDER
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                5
            ),
        ])
    )
    story.append(report_info)
    story.append(
        Spacer(1, 10)
    )
    # ---------------------------------
    # TRANSACTION HISTORY
    # ---------------------------------
    story.append(
        Paragraph(
            "Transaction History",
            section_style
        )
    )
    table_data = [
        [
            Paragraph("Date", table_header_style),
            Paragraph("Type", table_header_style),
            Paragraph("Category", table_header_style),
            Paragraph("Payment", table_header_style),
            Paragraph("Amount", table_header_style),
        ]
    ]
    for transaction in transactions:
        if transaction.transaction_type == "Income":
            category = (
                transaction.income_type
                or "Income"
            )
            amount_text = (
                f"+ ₹{float(transaction.amount):,.2f}"
            )
            amount_style = income_style
            type_style = income_style
        else:
            category = (
                transaction.category
                or "Other"
            )
            amount_text = (
                f"- ₹{float(transaction.amount):,.2f}"
            )
            amount_style = expense_style
            type_style = expense_style
        payment = (
            transaction.payment_mode
            or "—"
        )
        table_data.append(
            [
                Paragraph(
                    transaction.date.strftime(
                        "%d/%m/%Y"
                    ),
                    small_style
                ),
                Paragraph(
                    transaction.transaction_type,
                    type_style
                ),
                Paragraph(
                    str(category),
                    small_style
                ),
                Paragraph(
                    str(payment),
                    small_style
                ),
                Paragraph(
                    amount_text,
                    amount_style
                ),
            ]
        )
    if len(table_data) == 1:
        table_data.append(
            [
                Paragraph(
                    "No transactions found.",
                    small_style
                ),
                "",
                "",
                "",
                "",
            ]
        )
    transaction_table = Table(
        table_data,
        colWidths=[
            27 * mm,
            29 * mm,
            48 * mm,
            34 * mm,
            37 * mm,
        ],
        repeatRows=1,
    )
    transaction_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                NAVY
            ),
            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                WHITE
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.45,
                BORDER
            ),
            (
                "ROWBACKGROUNDS",
                (0, 1),
                (-1, -1),
                [
                    colors.white,
                    colors.HexColor("#F8FAFC")
                ]
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE"
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                5
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                5
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                5
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                5
            ),
        ])
    )
    story.append(transaction_table)
    story.append(
        Spacer(1, 10)
    )
    # ---------------------------------
    # FINAL NOTE
    # ---------------------------------
    note_table = Table(
        [
            [
                Paragraph(
                    "<b>KharchSetu</b> helps you track income, "
                    "expenses and financial records in one place.",
                    small_style
                )
            ]
        ],
        colWidths=[175 * mm],
    )
    note_table.setStyle(
        TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, -1),
                LIGHT_GREY
            ),
            (
                "BOX",
                (0, 0),
                (-1, -1),
                0.5,
                BORDER
            ),
            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                8
            ),
            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                8
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                6
            ),
        ])
    )
    story.append(note_table)
    story.append(
        Spacer(1, 10)
    )
    story.append(
        Paragraph(
            "Generated by KharchSetu • Developed by Subhash",
            footer_style
        )
    )
    # ---------------------------------
    # PAGE FOOTER
    # ---------------------------------
    def draw_page_footer(canvas, doc):
        canvas.saveState()
        page_width, page_height = A4
        canvas.setStrokeColor(
            colors.HexColor("#D9E1EA")
        )
        canvas.setLineWidth(0.5)
        canvas.line(
            14 * mm,
            10 * mm,
            page_width - 14 * mm,
            10 * mm
        )
        canvas.setFont(
            "Helvetica",
            7
        )
        canvas.setFillColor(MUTED)
        canvas.drawString(
            14 * mm,
            6 * mm,
            "KharchSetu • Developed by Subhash"
        )
        canvas.drawRightString(
            page_width - 14 * mm,
            6 * mm,
            f"Page {doc.page}"
        )
        canvas.restoreState()
    # ---------------------------------
    # BUILD PDF
    # ---------------------------------
    document.build(
        story,
        onFirstPage=draw_page_footer,
        onLaterPages=draw_page_footer,
    )
    return response
# =====================================================
# EXCEL REPORT
# =====================================================
@login_required
def download_excel_report(request):
    transactions = filtered_report_transactions(request)
    total_income = (
        transactions
        .filter(
            transaction_type="Income"
        )
        .aggregate(
            total=Sum("amount")
        )["total"] or 0
    )
    total_expense = (
        transactions
        .filter(
            transaction_type="Expense"
        )
        .aggregate(
            total=Sum("amount")
        )["total"] or 0
    )
    balance = (
        total_income
        - total_expense
    )
    # ---------------------------------
    # USER INFORMATION
    # ---------------------------------
    profile = getattr(
        request.user,
        "userprofile",
        None
    )
    if profile:
        full_name = profile.full_name
        mobile = profile.mobile
    else:
        full_name = (
            request.user.get_full_name()
            or request.user.username
        )
        mobile = "Not available"
    email = (
        request.user.email
        or "Not available"
    )
    # ---------------------------------
    # CREATE WORKBOOK
    # ---------------------------------
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Financial Report"
    # ---------------------------------
    # STYLES
    # ---------------------------------
    navy_fill = PatternFill(
        fill_type="solid",
        fgColor="0B1F3A"
    )
    light_fill = PatternFill(
        fill_type="solid",
        fgColor="F2F4F7"
    )
    summary_fill = PatternFill(
        fill_type="solid",
        fgColor="EAF4FF"
    )
    white_font = Font(
        color="FFFFFF",
        bold=True
    )
    title_font = Font(
        size=20,
        bold=True,
        color="0B1F3A"
    )
    subtitle_font = Font(
        size=11,
        color="667085"
    )
    heading_font = Font(
        size=13,
        bold=True,
        color="0B1F3A"
    )
    bold_font = Font(
        bold=True
    )
    thin_border = Border(
        left=Side(
            style="thin",
            color="D0D5DD"
        ),
        right=Side(
            style="thin",
            color="D0D5DD"
        ),
        top=Side(
            style="thin",
            color="D0D5DD"
        ),
        bottom=Side(
            style="thin",
            color="D0D5DD"
        ),
    )
    # ---------------------------------
    # HEADER
    # ---------------------------------
    sheet.merge_cells("A1:H1")
    sheet["A1"] = "KHARCHSETU"
    sheet["A1"].font = title_font
    sheet["A1"].alignment = Alignment(
        horizontal="center"
    )
    sheet.merge_cells("A2:H2")
    sheet["A2"] = "Personal Finance Manager"
    sheet["A2"].font = subtitle_font
    sheet["A2"].alignment = Alignment(
        horizontal="center"
    )
    sheet.merge_cells("A4:H4")
    sheet["A4"] = "FINANCIAL REPORT"
    sheet["A4"].font = heading_font
    sheet["A4"].alignment = Alignment(
        horizontal="center"
    )
    # ---------------------------------
    # USER INFORMATION
    # ---------------------------------
    sheet["A6"] = "User Information"
    sheet["A6"].font = heading_font
    user_information = [
        ("Name", full_name),
        ("Email", email),
        ("Mobile", mobile),
    ]
    row = 7
    for label, value in user_information:
        label_cell = sheet.cell(
            row=row,
            column=1,
            value=label
        )
        value_cell = sheet.cell(
            row=row,
            column=2,
            value=value
        )
        label_cell.font = bold_font
        label_cell.fill = light_fill
        label_cell.border = thin_border
        value_cell.border = thin_border
        row += 1
    # ---------------------------------
    # FINANCIAL SUMMARY
    # ---------------------------------
    summary_start = 12
    sheet.cell(
        row=summary_start,
        column=1,
        value="Financial Summary"
    ).font = heading_font
    summary_data = [
        ("Total Income", float(total_income)),
        ("Total Expenses", float(total_expense)),
        ("Current Balance", float(balance)),
    ]
    row = summary_start + 1
    for label, value in summary_data:
        label_cell = sheet.cell(
            row=row,
            column=1,
            value=label
        )
        value_cell = sheet.cell(
            row=row,
            column=2,
            value=value
        )
        label_cell.font = bold_font
        label_cell.fill = summary_fill
        label_cell.border = thin_border
        value_cell.border = thin_border
        value_cell.number_format = '₹#,##0.00'
        row += 1
    # ---------------------------------
    # TRANSACTION HISTORY
    # ---------------------------------
    transaction_start = 17
    sheet.cell(
        row=transaction_start,
        column=1,
        value="Transaction History"
    ).font = heading_font
    headers = [
        "Date",
        "Type",
        "Category / Income Type",
        "Payment Mode",
        "Payment App",
        "Amount",
        "Transaction ID",
        "Description",
    ]
    header_row = transaction_start + 1
    for column, header in enumerate(
        headers,
        start=1
    ):
        cell = sheet.cell(
            row=header_row,
            column=column,
            value=header
        )
        cell.fill = navy_fill
        cell.font = white_font
        cell.alignment = Alignment(
            horizontal="center"
        )
        cell.border = thin_border
    # ---------------------------------
    # TRANSACTIONS
    # ---------------------------------
    row = header_row + 1
    for transaction in transactions:
        if transaction.transaction_type == "Income":
            category = (
                transaction.income_type
                or "Income"
            )
        else:
            category = (
                transaction.category
                or "Other"
            )
        values = [
            transaction.date,
            transaction.transaction_type,
            category,
            transaction.payment_mode or "",
            transaction.payment_app or "",
            float(transaction.amount),
            transaction.transaction_id or "",
            transaction.description or "",
        ]
        for column, value in enumerate(
            values,
            start=1
        ):
            cell = sheet.cell(
                row=row,
                column=column,
                value=value
            )
            cell.border = thin_border
            cell.alignment = Alignment(
                vertical="center"
            )
            if column == 6:
                cell.number_format = '₹#,##0.00'
        row += 1
    # ---------------------------------
    # COLUMN WIDTHS
    # ---------------------------------
    widths = {
        "A": 15,
        "B": 15,
        "C": 24,
        "D": 18,
        "E": 20,
        "F": 16,
        "G": 25,
        "H": 35,
    }
    for column, width in widths.items():
        sheet.column_dimensions[
            column
        ].width = width
    # ---------------------------------
    # FREEZE HEADER
    # ---------------------------------
    sheet.freeze_panes = "A19"
    # ---------------------------------
    # FILTER
    # ---------------------------------
    if transactions.exists():
        last_row = row - 1
        sheet.auto_filter.ref = (
            f"A{header_row}:H{last_row}"
        )
    # ---------------------------------
    # FOOTER
    # ---------------------------------
    footer_row = row + 2
    sheet.merge_cells(
        start_row=footer_row,
        start_column=1,
        end_row=footer_row,
        end_column=8
    )
    sheet.cell(
        row=footer_row,
        column=1,
        value=(
            "Generated by KharchSetu "
            "• Developed by Subhash"
        )
    )
    sheet.cell(
        row=footer_row,
        column=1
    ).font = Font(
        italic=True,
        color="667085"
    )
    sheet.cell(
        row=footer_row,
        column=1
    ).alignment = Alignment(
        horizontal="center"
    )
    # ---------------------------------
    # DOWNLOAD RESPONSE
    # ---------------------------------
    response = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )
    response[
        "Content-Disposition"
    ] = (
        'attachment; '
        'filename="KharchSetu_Financial_Report.xlsx"'
    )
    workbook.save(response)
    return response