from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="api-docs", permanent=False)),
    path("swagger/", RedirectView.as_view(pattern_name="api-docs", permanent=False), name="swagger"),
    path("redoc/", RedirectView.as_view(pattern_name="api-redoc", permanent=False), name="redoc"),
    path("admin/", admin.site.urls),
    path("api/v1/", include("api.urls")),
]
# Media files are NOT served publicly: downloads go through owner-only API endpoints
# (documents/<id>/download/, emails/<id>/raw/, jobs/<id>/download/).
