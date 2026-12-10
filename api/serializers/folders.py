from rest_framework import serializers

from apps.documents.models import Folder


class FolderMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Folder
        fields = ("id", "name", "kind")


class FolderSerializer(serializers.ModelSerializer):
    email_count = serializers.IntegerField(read_only=True)
    document_count = serializers.IntegerField(read_only=True)
    disk_path = serializers.CharField(read_only=True)

    class Meta:
        model = Folder
        fields = ("id", "name", "slug", "kind", "disk_path", "email_count", "document_count", "created_at")
