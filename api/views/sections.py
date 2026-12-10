import csv

from django.http import Http404, HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.response import Response

from apps.documents import selectors
from apps.documents.models import CATEGORY_CHOICES, Document

from ..permissions import OwnedQuerysetMixin
from ..serializers.documents import DocumentSerializer
from ..serializers.sections import SectionSerializer


def _check_category(category):
    if category not in dict(CATEGORY_CHOICES):
        raise Http404


class SectionListAPIView(GenericAPIView):
    serializer_class = SectionSerializer
    pagination_class = None

    def get(self, request):
        return Response(self.get_serializer(selectors.section_counts(request.user), many=True).data)


class SectionDocumentListAPIView(OwnedQuerysetMixin, ListAPIView):
    queryset = Document.objects.select_related("folder")
    serializer_class = DocumentSerializer
    search_fields = ["title", "summary"]
    ordering_fields = ["created_at", "title"]

    def get_queryset(self):
        _check_category(self.kwargs["category"])
        return super().get_queryset().filter(category=self.kwargs["category"])


class SectionCsvAPIView(GenericAPIView):
    serializer_class = SectionSerializer
    pagination_class = None

    @extend_schema(responses={(200, "text/csv"): bytes})
    def get(self, request, category):
        _check_category(category)
        columns, rows = selectors.section_table(request.user, category)
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{category}.csv"'
        w = csv.writer(resp)
        w.writerow(["document", "folder", "created"] + columns)
        for r in rows:
            d = r["doc"]
            w.writerow([d.title, d.folder.name if d.folder else "", d.created_at.date()] + r["values"])
        return resp
