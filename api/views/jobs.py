from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListAPIView, ListCreateAPIView, RetrieveAPIView
from rest_framework.response import Response

from apps.documents import services, tasks
from apps.documents.models import Document, Job

from ..permissions import OwnedQuerysetMixin
from ..serializers.jobs import JobSerializer


class DocumentJobListCreateAPIView(ListCreateAPIView):
    serializer_class = JobSerializer

    def get_document(self):
        return get_object_or_404(Document, pk=self.kwargs["pk"], owner=self.request.user)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):  # API docs generation
            return Job.objects.none()
        return Job.objects.filter(owner=self.request.user, document_id=self.kwargs["pk"])

    def create(self, request, *args, **kwargs):
        doc = self.get_document()
        if request.user.profile.runs_left <= 0:
            return Response(
                {"detail": "No AI runs left this month. Upgrade your plan."}, status=status.HTTP_402_PAYMENT_REQUIRED
            )
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = serializer.save(owner=request.user, document=doc)
        tasks.run_job.delay(job.pk)
        job.refresh_from_db()
        return Response(self.get_serializer(job).data, status=status.HTTP_202_ACCEPTED)


class JobListAPIView(OwnedQuerysetMixin, ListAPIView):
    queryset = Job.objects.all()
    serializer_class = JobSerializer
    filterset_fields = ["status", "task", "document"]


class JobRetrieveAPIView(OwnedQuerysetMixin, RetrieveAPIView):
    queryset = Job.objects.all()
    serializer_class = JobSerializer


class JobDownloadAPIView(OwnedQuerysetMixin, GenericAPIView):
    queryset = Job.objects.filter(status="done").select_related("document")
    serializer_class = JobSerializer

    @extend_schema(
        responses={(200, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"): bytes}
    )
    def get(self, request, pk):
        job = self.get_object()
        return FileResponse(services.result_to_docx(job), as_attachment=True, filename=f"result-{job.pk}.docx")
