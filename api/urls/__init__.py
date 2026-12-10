from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

urlpatterns = [
    # Auth: register, login, Google login, logout, tokens, verify email, passwords, me, plans
    path("auth/", include("api.urls.account")),
    # Documents
    path("folders/", include("api.urls.folders")),
    path("documents/", include("api.urls.documents")),
    path("jobs/", include("api.urls.jobs")),
    path("automations/", include("api.urls.automations")),
    path("sections/", include("api.urls.sections")),
    # Email inbox
    path("mailbox/", include("api.urls.mailbox")),
    path("emails/", include("api.urls.emails")),
    # Health check
    path("health/", include("api.urls.health")),
    # API docs
    path("schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api-schema"), name="api-docs"),
    path("redoc/", SpectacularRedocView.as_view(url_name="api-schema"), name="api-redoc"),
]
