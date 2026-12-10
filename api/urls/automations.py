from django.urls import path

from ..views.automations import AutomationListCreateAPIView, AutomationRetrieveUpdateDestroyAPIView

urlpatterns = [
    path("", AutomationListCreateAPIView.as_view(), name="api-automation-list"),
    path("<int:pk>/", AutomationRetrieveUpdateDestroyAPIView.as_view(), name="api-automation-detail"),
]
