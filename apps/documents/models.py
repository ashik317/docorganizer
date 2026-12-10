import os

from django.conf import settings
from django.db import models
from django.utils.text import slugify

from apps.common.models import TimeStampedModel

# Sections that documents are auto-sorted into after AI reads them
CATEGORY_CHOICES = [
    ("invoice", "Invoices"),
    ("receipt", "Receipts"),
    ("contract", "Contracts"),
    ("resume", "Resumes / CVs"),
    ("bank_statement", "Bank statements"),
    ("purchase_order", "Purchase orders"),
    ("letter", "Letters"),
    ("report", "Reports"),
    ("other", "Other"),
]
CATEGORY_KEYS = [c[0] for c in CATEGORY_CHOICES]


class Folder(TimeStampedModel):
    KIND_CHOICES = [
        ("sender", "Sender"),
        ("subject", "Subject"),
        ("domain", "Sender domain"),
        ("category", "Category"),
        ("manual", "Manual"),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="folders")
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default="manual", db_index=True)

    class Meta:
        db_table = "documents_folder"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["owner", "kind", "name"], name="uniq_folder_per_owner")]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = (slugify(self.name) or "folder")[:150]
        super().save(*args, **kwargs)

    @property
    def disk_path(self):
        return f"user_{self.owner_id}/{self.kind}/{self.slug}"

    @classmethod
    def get_or_make(cls, owner, kind, name):
        name = (name or "Unknown").strip()[:150] or "Unknown"
        folder, _ = cls.objects.get_or_create(owner=owner, kind=kind, name=name)
        return folder


def folder_upload_path(instance, filename):
    if getattr(instance, "folder_id", None):
        return f"{instance.folder.disk_path}/{filename}"
    return f"user_{instance.owner_id}/uploads/{filename}"


class Document(TimeStampedModel):
    SOURCE_CHOICES = [("upload", "Upload"), ("email", "Email attachment"), ("api", "API")]
    STATUS_CHOICES = [("pending", "Pending"), ("processing", "Processing"), ("done", "Done"), ("failed", "Failed")]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=folder_upload_path, max_length=500)
    folder = models.ForeignKey(Folder, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents")
    email = models.ForeignKey(
        "inbox.EmailMessage", on_delete=models.CASCADE, null=True, blank=True, related_name="attachments"
    )
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="upload")
    extracted_text = models.TextField(blank=True)

    # Filled automatically by AI (Celery task)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="pending", db_index=True)
    error = models.TextField(blank=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, blank=True, db_index=True)
    data = models.JSONField(default=dict, blank=True)  # {"invoice_number": "...", "total": 500}
    summary = models.TextField(blank=True)
    processed = models.BooleanField(default=False)

    class Meta:
        db_table = "documents_document"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "category"])]

    def __str__(self):
        return self.title

    @property
    def extension(self):
        return os.path.splitext(self.file.name)[1].lower().lstrip(".")


class Automation(TimeStampedModel):
    TASK_CHOICES = [
        ("summarize", "Summarize"),
        ("extract", "Extract fields (JSON)"),
        ("classify", "Classify document type"),
        ("custom", "Custom instruction"),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="automations")
    name = models.CharField(max_length=120)
    task = models.CharField(max_length=20, choices=TASK_CHOICES, default="summarize")
    instructions = models.TextField(
        blank=True,
        help_text="For 'Extract': comma-separated field names (e.g. invoice_number, date, total). "
        "For 'Classify': comma-separated categories. For 'Custom': your prompt.",
    )

    class Meta:
        db_table = "documents_automation"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Job(TimeStampedModel):
    STATUS_CHOICES = [("pending", "Pending"), ("done", "Done"), ("failed", "Failed")]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="jobs")
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="jobs")
    automation = models.ForeignKey(Automation, on_delete=models.SET_NULL, null=True, blank=True)
    task = models.CharField(max_length=20, choices=Automation.TASK_CHOICES)
    instructions = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending", db_index=True)
    result = models.TextField(blank=True)
    error = models.TextField(blank=True)

    class Meta:
        db_table = "documents_job"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_task_display()} on {self.document}"
