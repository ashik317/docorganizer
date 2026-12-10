from rest_framework import serializers

from apps.inbox.models import Mailbox


class MailboxSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        style={"input_type": "password"},
        help_text="IMAP / App Password. Omit to keep the saved one.",
    )
    has_password = serializers.SerializerMethodField()

    class Meta:
        model = Mailbox
        fields = (
            "id",
            "username",
            "password",
            "has_password",
            "imap_host",
            "imap_port",
            "mail_folder",
            "group_by",
            "auto_process_attachments",
            "is_active",
            "last_synced_at",
            "last_error",
        )
        read_only_fields = ("last_synced_at", "last_error")

    def get_has_password(self, obj) -> bool:
        return bool(obj.password_encrypted)

    def validate(self, attrs):
        if not (self.instance and self.instance.password_encrypted) and not attrs.get("password"):
            raise serializers.ValidationError({"password": "Password is required the first time."})
        return attrs

    def _save_password(self, instance, password):
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password_encrypted"])
        return instance

    def create(self, validated_data):
        password = validated_data.pop("password", "")
        return self._save_password(super().create(validated_data), password)

    def update(self, instance, validated_data):
        password = validated_data.pop("password", "")
        return self._save_password(super().update(instance, validated_data), password)
