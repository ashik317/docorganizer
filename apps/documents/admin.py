from django.contrib import admin

from .models import Automation, Document, Folder, Job


@admin.register(Folder)
class FolderAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "owner", "created_at")
    list_filter = ("kind",)
    search_fields = ("name", "owner__email")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "category", "status", "folder", "source", "created_at")
    list_filter = ("category", "status", "source")
    search_fields = ("title", "owner__email")
    raw_id_fields = ("folder", "email")


@admin.register(Automation)
class AutomationAdmin(admin.ModelAdmin):
    list_display = ("name", "task", "owner")


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("document", "task", "status", "owner", "created_at")
    list_filter = ("status", "task")
