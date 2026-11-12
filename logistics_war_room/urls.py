"""Root URL configuration for the Logistics War Room project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("procurement/", include("procurement.urls")),
    path("scoring/", include("scoring.urls")),
    path("gate/", include("gate.urls")),
    path("recovery/", include("recovery.urls")),
    path("contracts/", include("contracts.urls")),
    path("delivery/", include("delivery.urls")),
    path("payments/", include("payments.urls")),
    path("audit/", include("audit.urls")),
    path("evaluation/", include("evaluation.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
