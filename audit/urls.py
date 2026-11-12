from django.urls import path

from . import views

app_name = "audit"

urlpatterns = [
    path("integrity/", views.integrity_check_view, name="integrity_check"),
    path("trail/", views.trail_search, name="trail_search"),
    path("trail/export/", views.trail_export, name="trail_export"),
]
