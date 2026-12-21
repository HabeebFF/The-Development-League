from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.league.urls")),
    path("api/v1/", include("apps.ingest.urls")),
    path("api/v1/", include("apps.maps.urls")),
    path("api/v1/", include("apps.rotations.urls")),
    path("api/v1/", include("apps.coach.urls")),
    path("api/v1/", include("apps.analytics.urls")),
    path("api/v1/", include("apps.protection.urls")),
    path("api/v1/", include("apps.predictions.urls")),
    path("api/v1/", include("apps.scrims.urls")),
    path("api/v1/", include("apps.shop.urls")),
    path("api/v1/", include("apps.dc.urls")),
    path("api/v1/", include("apps.tournaments.urls")),
    path("api/v1/", include("apps.socials.urls")),
    path("api/v1/", include("apps.monthly.urls")),
    path("api/v1/", include("apps.partners.staff_urls")),
    path("api/partner/v1/", include("apps.partners.urls")),
]

if settings.DEBUG:  # uploaded files (map images) in development; S3 serves them in production
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
