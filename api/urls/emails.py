from django.urls import path

from ..views.emails import EmailListAPIView, EmailRawAPIView, EmailRetrieveDestroyAPIView, EmlImportAPIView

urlpatterns = [
    path("", EmailListAPIView.as_view(), name="api-email-list"),
    path("import/", EmlImportAPIView.as_view(), name="api-email-import"),
    path("<int:pk>/", EmailRetrieveDestroyAPIView.as_view(), name="api-email-detail"),
    path("<int:pk>/raw/", EmailRawAPIView.as_view(), name="api-email-raw"),
]
