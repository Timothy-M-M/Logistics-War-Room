from django.urls import path

from . import views

app_name = "scoring"

urlpatterns = [
    path("assigned/", views.assigned_bids, name="assigned_bids"),
    path("tenders/<int:pk>/rank/", views.rank_tender, name="rank_tender"),
]
