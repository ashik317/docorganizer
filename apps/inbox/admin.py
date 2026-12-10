from django.contrib import admin

from .models import EmailMessage, Mailbox


@admin.register(Mailbox)
class MailboxAdmin(admin.ModelAdmin):
    list_display = ("username", "owner", "group_by", "is_active", "last_synced_at")
    list_filter = ("group_by", "is_active")
    exclude = ("password_encrypted",)


@admin.register(EmailMessage)
class EmailAdmin(admin.ModelAdmin):
    list_display = ("subject", "sender_email", "folder", "owner", "received_at")
    search_fields = ("subject", "sender_email", "sender_name")
    raw_id_fields = ("folder",)
