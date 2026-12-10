from django.urls import path

from ..views.documents import (
    DocumentDownloadAPIView,
    DocumentListCreateAPIView,
    DocumentReprocessAPIView,
    DocumentRetrieveUpdateDestroyAPIView,
)
from ..views.jobs import DocumentJobListCreateAPIView

urlpatterns = [
    path("", DocumentListCreateAPIView.as_view(), name="api-document-list"),
    path("<int:pk>/", DocumentRetrieveUpdateDestroyAPIView.as_view(), name="api-document-detail"),
    path("<int:pk>/download/", DocumentDownloadAPIView.as_view(), name="api-document-download"),
    path("<int:pk>/reprocess/", DocumentReprocessAPIView.as_view(), name="api-document-reprocess"),
    path("<int:pk>/jobs/", DocumentJobListCreateAPIView.as_view(), name="api-document-jobs"),
]
