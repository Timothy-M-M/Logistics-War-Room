from django.urls import path

from . import views

app_name = "delivery"

urlpatterns = [
    path("receipts/", views.receipt_list, name="receipt_list"),
    path("receipts/<int:pk>/", views.receipt_detail, name="receipt_detail"),
    path("receive/", views.receive_goods, name="receive_goods"),
]
