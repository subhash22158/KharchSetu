from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("expenses/", include("expenses.urls")),
    path("income/", include("income.urls")),
    path("ledger/", include("ledger.urls")),
]