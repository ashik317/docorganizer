from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.documents import tasks
from apps.documents.models import Document

from ..permissions import OwnedQuerysetMixin
from ..serializers.documents import DocumentDetailSerializer, DocumentSerializer, DocumentUploadSerializer


class DocumentListCreateAPIView(OwnedQuerysetMixin, ListCreateAPIView):
    queryset = Document.objects.select_related("folder")
    parser_classes = [MultiPartParser, FormParser]
    filterset_fields = ["category", "status", "source", "folder"]
    search_fields = ["title", "summary"]
    ordering_fields = ["created_at", "title", "category"]

    def get_serializer_class(self):
        return DocumentUploadSerializer if self.request.method == "POST" else DocumentSerializer

    @extend_schema(request=DocumentUploadSerializer, responses={202: DocumentSerializer})
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save(owner=request.user, source="api")
        tasks.process_document.delay(doc.pk)
        doc.refresh_from_db()
        return Response(DocumentSerializer(doc, context={"request": request}).data, status=status.HTTP_202_ACCEPTED)


class DocumentRetrieveUpdateDestroyAPIView(OwnedQuerysetMixin, RetrieveUpdateDestroyAPIView):
    queryset = Document.objects.select_related("folder")
    serializer_class = DocumentDetailSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]

    def perform_destroy(self, instance):
        instance.file.delete(save=False)
        instance.delete()


class DocumentDownloadAPIView(OwnedQuerysetMixin, GenericAPIView):
    queryset = Document.objects.all()
    serializer_class = DocumentSerializer

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, pk):
        doc = self.get_object()
        return FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.file.name.rsplit("/", 1)[-1])


class DocumentReprocessAPIView(OwnedQuerysetMixin, GenericAPIView):
    queryset = Document.objects.all()
    serializer_class = DocumentSerializer

    @extend_schema(request=None, responses={202: DocumentSerializer})
    def post(self, request, pk):
        doc = self.get_object()
        tasks.process_document.delay(doc.pk)
        doc.refresh_from_db()
        return Response(self.get_serializer(doc).data, status=status.HTTP_202_ACCEPTED)
