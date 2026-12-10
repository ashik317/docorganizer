from rest_framework import serializers

from apps.documents.models import Automation


class AutomationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Automation
        fields = ("id", "name", "task", "instructions", "created_at", "updated_at")
        read_only_fields = ("created_at", "updated_at")
