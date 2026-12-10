from rest_framework import serializers

from apps.documents.models import Automation, Job


class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model = Job
        fields = (
            "id",
            "document",
            "automation",
            "task",
            "instructions",
            "status",
            "result",
            "error",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("document", "status", "result", "error", "created_at", "updated_at")
        extra_kwargs = {"task": {"required": False}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["automation"].queryset = Automation.objects.filter(owner=request.user)

    def validate(self, attrs):
        auto = attrs.get("automation")
        if auto:  # automation overrides task + instructions
            attrs["task"], attrs["instructions"] = auto.task, auto.instructions
        attrs.setdefault("task", "summarize")
        return attrs
