from django.urls import path

from . import views

app_name = "evaluation"

urlpatterns = [
    path("", views.index, name="index"),
    path("incidents/<int:pk>/run/", views.run_incident, name="run_incident"),
    path("export/", views.export, name="export"),
    path("panel/", views.panel_rank, name="panel_rank"),
]
