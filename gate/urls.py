from django.urls import path

from . import views

app_name = "gate"

urlpatterns = [
    path("awards/", views.award_queue, name="award_queue"),
    path("recoveries/", views.recovery_queue, name="recovery_queue"),
    path("recommendations/<int:pk>/", views.approval_screen, name="approval_screen"),
    path("flaws/<int:pk>/respond/", views.respond_to_flaw, name="respond_to_flaw"),
]
