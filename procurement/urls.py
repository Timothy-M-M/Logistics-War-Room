from django.urls import path

from . import views

app_name = "procurement"

urlpatterns = [
    path("tenders/", views.tender_list, name="tender_list"),
    path("tenders/new/", views.tender_create, name="tender_create"),
    path("tenders/<int:pk>/", views.tender_detail, name="tender_detail"),
    path("suppliers/", views.supplier_list, name="supplier_list"),
    path("suppliers/<int:pk>/", views.supplier_detail, name="supplier_detail"),
    path("my-bids/", views.my_bids, name="my_bids"),
    path("tenders/<int:tender_id>/bid/", views.bid_create, name="bid_create"),
]
