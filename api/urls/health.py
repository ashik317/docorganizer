from django.urls import path

from ..views.health import HealthAPIView

urlpatterns = [
    path("", HealthAPIView.as_view(), name="api-health"),
]
