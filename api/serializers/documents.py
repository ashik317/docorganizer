from django.urls import reverse
from rest_framework import serializers

from apps.documents.models import Document
from apps.documents.validators import validate_upload

from .folders import FolderMiniSerializer


class DocumentSerializer(serializers.ModelSerializer):
    folder = FolderMiniSerializer(read_only=True)
    file = serializers.SerializerMethodField(help_text="Authenticated download URL")
    category_label = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Document
        fields = (
            "id",
            "title",
            "file",
            "source",
            "status",
            "category",
            "category_label",
            "data",
            "summary",
            "folder",
            "email",
            "processed",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "file",
            "source",
            "status",
            "summary",
            "folder",
            "email",
            "processed",
            "created_at",
            "updated_at",
        )

    def get_file(self, obj) -> str:
        url = reverse("api-document-download", args=[obj.pk])
        request = self.context.get("request")
        return request.build_absolute_uri(url) if request else url


class DocumentDetailSerializer(DocumentSerializer):
    class Meta(DocumentSerializer.Meta):
        fields = DocumentSerializer.Meta.fields + ("extracted_text", "error")
        read_only_fields = DocumentSerializer.Meta.read_only_fields + ("extracted_text", "error")


class DocumentUploadSerializer(serializers.ModelSerializer):
    title = serializers.CharField(required=False, allow_blank=True, max_length=255)

    class Meta:
        model = Document
        fields = ("id", "title", "file")

    def validate_file(self, f):
        return validate_upload(f)

    def create(self, validated_data):
        if not validated_data.get("title"):
            validated_data["title"] = validated_data["file"].name[:255]
        return super().create(validated_data)
