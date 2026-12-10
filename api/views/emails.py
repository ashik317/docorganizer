from django.http import FileResponse, Http404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListAPIView, RetrieveDestroyAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.inbox.mail import store_email
from apps.inbox.models import EmailMessage

from ..permissions import OwnedQuerysetMixin
from ..serializers.emails import (
    EmailDetailSerializer,
    EmailSerializer,
    EmlImportSerializer,
    ImportResultSerializer,
)


class EmailListAPIView(OwnedQuerysetMixin, ListAPIView):
    queryset = EmailMessage.objects.select_related("folder")
    serializer_class = EmailSerializer
    filterset_fields = ["folder", "sender_email"]
    search_fields = ["subject", "sender_name", "sender_email", "body"]
    ordering_fields = ["received_at", "subject"]


class EmailRetrieveDestroyAPIView(OwnedQuerysetMixin, RetrieveDestroyAPIView):
    queryset = EmailMessage.objects.select_related("folder").prefetch_related("attachments__folder")
    serializer_class = EmailDetailSerializer

    def perform_destroy(self, instance):
        for doc in instance.attachments.all():
            doc.file.delete(save=False)
        instance.raw_file.delete(save=False)
        instance.delete()


class EmailRawAPIView(OwnedQuerysetMixin, GenericAPIView):
    queryset = EmailMessage.objects.all()
    serializer_class = EmailSerializer

    @extend_schema(responses={(200, "message/rfc822"): bytes})
    def get(self, request, pk):
        em = self.get_object()
        if not em.raw_file:
            raise Http404
        return FileResponse(em.raw_file.open("rb"), as_attachment=True, filename=em.raw_file.name.rsplit("/", 1)[-1])


class EmlImportAPIView(GenericAPIView):
    serializer_class = EmlImportSerializer
    parser_classes = [MultiPartParser]

    @extend_schema(responses={201: ImportResultSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group_by = serializer.validated_data["group_by"]
        n = sum(1 for f in serializer.validated_data["files"] if store_email(request.user, f.read(), group_by))
        return Response({"imported": n}, status=status.HTTP_201_CREATED)
