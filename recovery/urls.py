from django.urls import path

from . import views

app_name = "recovery"

urlpatterns = [
    path("incidents/", views.incident_list, name="incident_list"),
    path("incidents/<int:pk>/", views.incident_detail, name="incident_detail"),
    path("incidents/<int:pk>/recover/", views.recover_view, name="recover"),
    path("shipments/", views.shipment_list, name="shipment_list"),
    path("shipments/link/", views.link_shipment, name="link_shipment"),
    path("detector/", views.run_detector_view, name="run_detector"),
]
