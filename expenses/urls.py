from django.urls import path
from . import views

urlpatterns = [
    path("add/", views.add_expense, name="add_expense"),

    path(
        "create-category/",
        views.create_category,
        name="create_category"
    ),
]