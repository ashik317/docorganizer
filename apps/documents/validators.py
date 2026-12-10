import os

from rest_framework import serializers

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def validate_upload(f):
    if os.path.splitext(f.name)[1].lower() not in ALLOWED_EXTENSIONS:
        raise serializers.ValidationError("Upload a PDF, DOCX, TXT, MD or CSV file.")
    if f.size > MAX_UPLOAD_BYTES:
        raise serializers.ValidationError("Max file size is 10 MB.")
    return f
