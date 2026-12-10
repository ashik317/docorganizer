from django.conf import settings
from django.db import models

from apps.common.models import TimeStampedModel
from apps.documents.models import Folder, folder_upload_path


class Mailbox(TimeStampedModel):
    GROUP_CHOICES = [
        ("sender", "Sender name (e.g. 'Amazon', 'John Smith')"),
        ("domain", "Sender domain (e.g. 'amazon.com')"),
        ("subject", "Subject (Re:/Fwd: removed)"),
    ]

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mailbox")
    imap_host = models.CharField(max_length=200, default="imap.gmail.com")
    imap_port = models.PositiveIntegerField(default=993)
    username = models.CharField(max_length=200, help_text="Your full email address")
    password_encrypted = models.TextField(blank=True)
    mail_folder = models.CharField(max_length=100, default="INBOX")
    group_by = models.CharField(max_length=10, choices=GROUP_CHOICES, default="sender")
    auto_process_attachments = models.BooleanField(
        default=True, help_text="Run AI on attachments (uses your monthly runs)"
    )
    is_active = models.BooleanField(default=True, help_text="Include in automatic sync")
    last_uid = models.PositiveBigIntegerField(default=0)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)

    class Meta:
        db_table = "inbox_mailbox"
        verbose_name_plural = "mailboxes"

    def __str__(self):
        return self.username

    # Password is stored encrypted, never in plain text
    def set_password(self, raw):
        from .crypto import encrypt

        self.password_encrypted = encrypt(raw)

    def get_password(self):
        from .crypto import decrypt

        return decrypt(self.password_encrypted)


class EmailMessage(TimeStampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="emails")
    folder = models.ForeignKey(Folder, on_delete=models.SET_NULL, null=True, related_name="emails")
    message_id = models.CharField(max_length=500)
    sender_name = models.CharField(max_length=255, blank=True)
    sender_email = models.CharField(max_length=255, blank=True, db_index=True)
    subject = models.CharField(max_length=500, blank=True)
    body = models.TextField(blank=True)
    received_at = models.DateTimeField(null=True, blank=True, db_index=True)
    raw_file = models.FileField(upload_to=folder_upload_path, max_length=500, blank=True)  # original .eml

    class Meta:
        db_table = "inbox_email"
        ordering = ["-received_at", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["owner", "message_id"], name="uniq_email_per_owner")]

    def __str__(self):
        return self.subject or "(no subject)"
