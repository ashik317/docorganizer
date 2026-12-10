from rest_framework import serializers

from apps.documents.models import CATEGORY_CHOICES


class SectionSerializer(serializers.Serializer):
    key = serializers.ChoiceField(choices=CATEGORY_CHOICES)
    label = serializers.CharField()
    count = serializers.IntegerField()
