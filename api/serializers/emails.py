from rest_framework import serializers

from apps.inbox.models import EmailMessage, Mailbox

from .documents import DocumentSerializer
from .folders import FolderMiniSerializer


class EmailSerializer(serializers.ModelSerializer):
    folder = FolderMiniSerializer(read_only=True)
    attachment_count = serializers.IntegerField(source="attachments.count", read_only=True)

    class Meta:
        model = EmailMessage
        fields = ("id", "subject", "sender_name", "sender_email", "received_at", "folder", "attachment_count")


class EmailDetailSerializer(EmailSerializer):
    attachments = DocumentSerializer(many=True, read_only=True)

    class Meta(EmailSerializer.Meta):
        fields = EmailSerializer.Meta.fields + ("body", "attachments")


class EmlImportSerializer(serializers.Serializer):
    files = serializers.ListField(child=serializers.FileField(), allow_empty=False)
    group_by = serializers.ChoiceField(choices=Mailbox.GROUP_CHOICES, default="sender")


class ImportResultSerializer(serializers.Serializer):
    imported = serializers.IntegerField()
