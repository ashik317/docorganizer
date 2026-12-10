from django.urls import path

from ..views.folders import FolderListAPIView, FolderRetrieveAPIView

urlpatterns = [
    path("", FolderListAPIView.as_view(), name="api-folder-list"),
    path("<int:pk>/", FolderRetrieveAPIView.as_view(), name="api-folder-detail"),
]
