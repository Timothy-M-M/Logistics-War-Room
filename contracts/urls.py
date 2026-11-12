from django.urls import path

from . import views

app_name = "contracts"

urlpatterns = [
    path("negotiations/", views.negotiation_list, name="negotiation_list"),
    path("negotiations/<int:pk>/finalise/", views.finalise_contract, name="finalise_contract"),
    path("lpos/", views.lpo_list, name="lpo_list"),
    path("lpos/<int:pk>/", views.lpo_detail, name="lpo_detail"),
]
