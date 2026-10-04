from django.urls import path
from . import views


urlpatterns = [

    path(
        "",
        views.ledger_home,
        name="ledger"
    ),

    path(
        "transaction/<int:transaction_id>/",
        views.transaction_detail,
        name="transaction_detail"
    ),

    path(
        "download-pdf/",
        views.download_pdf_report,
        name="download_pdf_report"
    ),

    path(
        "download-excel/",
        views.download_excel_report,
        name="download_excel_report"
    ),

]