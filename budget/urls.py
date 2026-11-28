from django.urls import path
from . import views

urlpatterns = [
    path("", views.budget_home, name="budget"),
    path("delete/<int:budget_id>/", views.delete_budget, name="delete_budget"),
]
