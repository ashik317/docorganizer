from django.urls import path

from ..views.sections import SectionCsvAPIView, SectionDocumentListAPIView, SectionListAPIView

urlpatterns = [
    path("", SectionListAPIView.as_view(), name="api-section-list"),
    path("<str:category>/", SectionDocumentListAPIView.as_view(), name="api-section-documents"),
    path("<str:category>/csv/", SectionCsvAPIView.as_view(), name="api-section-csv"),
]
