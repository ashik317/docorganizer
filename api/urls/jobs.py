from django.urls import path

from ..views.jobs import JobDownloadAPIView, JobListAPIView, JobRetrieveAPIView

urlpatterns = [
    path("", JobListAPIView.as_view(), name="api-job-list"),
    path("<int:pk>/", JobRetrieveAPIView.as_view(), name="api-job-detail"),
    path("<int:pk>/download/", JobDownloadAPIView.as_view(), name="api-job-download"),
]
