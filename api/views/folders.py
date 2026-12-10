from django.db.models import Count
from rest_framework.generics import ListAPIView, RetrieveAPIView

from apps.documents.models import Folder

from ..permissions import OwnedQuerysetMixin
from ..serializers.folders import FolderSerializer

FOLDERS = Folder.objects.annotate(
    email_count=Count("emails", distinct=True), document_count=Count("documents", distinct=True)
).order_by("name")


class FolderListAPIView(OwnedQuerysetMixin, ListAPIView):
    serializer_class = FolderSerializer
    queryset = FOLDERS
    filterset_fields = ["kind"]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]


class FolderRetrieveAPIView(OwnedQuerysetMixin, RetrieveAPIView):
    serializer_class = FolderSerializer
    queryset = FOLDERS
