import logging

from celery import shared_task

from . import services
from .models import Document, Job

log = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def process_document(self, document_id, move_to_category_folder=True):
    doc = Document.objects.select_related("owner__profile").filter(pk=document_id).first()
    if not doc:
        return None
    doc.status, doc.error = "processing", ""
    doc.save(update_fields=["status", "error"])
    try:
        if not doc.extracted_text:
            doc.extracted_text = services.extract_text(doc.file.path, doc.extension)
            doc.save(update_fields=["extracted_text"])

        profile = doc.owner.profile
        if profile.runs_left <= 0:
            doc.status, doc.error = "failed", "No AI runs left this month — upgrade your plan."
            doc.save(update_fields=["status", "error"])
            return doc.pk

        services.auto_process(doc)
        profile.use_run()
        if move_to_category_folder and doc.source != "email":
            services.file_into_category_folder(doc)
        doc.status = "done"
        doc.save(update_fields=["status"])
    except Exception as e:  # noqa: BLE001
        log.exception("process_document %s failed", document_id)
        doc.status, doc.error = "failed", str(e)[:2000]
        doc.save(update_fields=["status", "error"])
    return doc.pk


@shared_task
def run_job(job_id):
    job = Job.objects.select_related("document", "owner__profile").filter(pk=job_id).first()
    if not job:
        return None
    profile = job.owner.profile
    if profile.runs_left <= 0:
        job.status, job.error = "failed", "No AI runs left this month — upgrade your plan."
    else:
        try:
            job.result = services.run_ai(job.task, job.instructions, job.document.extracted_text)
            job.status = "done"
            profile.use_run()
        except Exception as e:  # noqa: BLE001
            job.status, job.error = "failed", str(e)[:2000]
    job.save(update_fields=["status", "result", "error", "updated_at"])
    return job.pk
