import io
import shutil
import tempfile

import docx
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import Document, Folder

MEDIA = tempfile.mkdtemp()


def docx_file(name, text):
    d = docx.Document()
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    return SimpleUploadedFile(name, buf.getvalue())


@override_settings(MEDIA_ROOT=MEDIA, ANTHROPIC_API_KEY="")
class DocumentApiTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("o@x.com", "pw-Str0ng!", is_email_verified=True)
        self.other = User.objects.create_user("x@x.com", "pw-Str0ng!", is_email_verified=True)
        self.client.force_authenticate(self.user)

    def upload(self, name="inv.docx", text="INVOICE #55 Total: $120.00 Date: 2026-12-01"):
        return self.client.post(reverse("api-document-list"), {"file": docx_file(name, text)}, format="multipart")

    def test_upload_is_processed_and_sorted(self):
        r = self.upload()
        self.assertEqual(r.status_code, 202, r.data)
        doc = Document.objects.get(pk=r.data["id"])
        self.assertEqual(doc.status, "done")
        self.assertEqual(doc.category, "invoice")
        self.assertEqual(doc.data["total"], "$120.00")
        self.assertEqual(doc.folder.name, "Invoices")
        self.assertIn("category/invoices/", doc.file.name)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.runs_this_month, 1)

    def test_reject_bad_file_type(self):
        r = self.client.post(
            reverse("api-document-list"), {"file": SimpleUploadedFile("x.exe", b"MZ")}, format="multipart"
        )
        self.assertEqual(r.status_code, 400)

    def test_list_filter_sections_and_patch(self):
        self.upload()
        self.upload("cv.docx", "Curriculum Vitae - Rahim, 5 years experience")
        r = self.client.get(reverse("api-document-list"), {"category": "resume"})
        self.assertEqual(r.data["count"], 1)
        sections = {s["key"]: s["count"] for s in self.client.get(reverse("api-section-list")).data}
        self.assertEqual(sections["invoice"], 1)
        self.assertEqual(sections["resume"], 1)
        r = self.client.get(reverse("api-section-documents", args=["invoice"]))
        self.assertEqual(r.data["count"], 1)
        # user corrects AI result
        doc_id = r.data["results"][0]["id"]
        r = self.client.patch(
            reverse("api-document-detail", args=[doc_id]),
            {"category": "receipt", "data": {"total": "$121"}},
            format="json",
        )
        self.assertEqual(r.data["category"], "receipt")

    def test_download_and_jobs(self):
        doc_id = self.upload().data["id"]
        r = self.client.get(reverse("api-document-download", args=[doc_id]))
        self.assertEqual(r.status_code, 200)
        r = self.client.post(
            reverse("api-document-jobs", args=[doc_id]), {"task": "extract", "instructions": "invoice_number,total"}
        )
        self.assertEqual(r.status_code, 202, r.data)
        self.assertEqual(r.data["status"], "done")
        self.assertEqual(self.client.get(reverse("api-job-list")).data["count"], 1)

    def test_automation_crud(self):
        r = self.client.post(
            reverse("api-automation-list"), {"name": "Inv", "task": "extract", "instructions": "total"}
        )
        self.assertEqual(r.status_code, 201)
        pk = r.data["id"]
        self.client.patch(reverse("api-automation-detail", args=[pk]), {"name": "Invoices"})
        self.assertEqual(self.client.get(reverse("api-automation-detail", args=[pk])).data["name"], "Invoices")
        self.assertEqual(self.client.delete(reverse("api-automation-detail", args=[pk])).status_code, 204)

    def test_users_cannot_see_each_others_data(self):
        doc_id = self.upload().data["id"]
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(reverse("api-document-detail", args=[doc_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("api-document-download", args=[doc_id])).status_code, 404)
        self.assertEqual(self.client.get(reverse("api-document-list")).data["count"], 0)
        self.assertEqual(self.client.get(reverse("api-folder-list")).data["count"], 0)

    def test_usage_limit(self):
        self.user.profile.runs_this_month = 20
        self.user.profile.usage_period = __import__("django.utils.timezone", fromlist=["now"]).now().strftime("%Y-%m")
        self.user.profile.save()
        doc = Document.objects.get(pk=self.upload().data["id"])
        self.assertEqual(doc.status, "failed")
        self.assertIn("No AI runs left", doc.error)

    def test_section_csv_export(self):
        self.upload()
        r = self.client.get(reverse("api-section-csv", args=["invoice"]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "text/csv")
        lines = r.content.decode().strip().splitlines()
        self.assertTrue(lines[0].startswith("document,folder,created,"))
        self.assertIn("total", lines[0])
        self.assertEqual(len(lines), 2)
        self.assertEqual(self.client.get(reverse("api-section-csv", args=["nope"])).status_code, 404)

    def test_job_result_as_docx(self):
        doc_id = self.upload().data["id"]
        job_id = self.client.post(reverse("api-document-jobs", args=[doc_id]), {"task": "summarize"}).data["id"]
        r = self.client.get(reverse("api-job-download", args=[job_id]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("result-", r["Content-Disposition"])
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(reverse("api-job-download", args=[job_id])).status_code, 404)

    def test_folder_detail(self):
        self.upload()
        folder = Folder.objects.get(owner=self.user)
        r = self.client.get(reverse("api-folder-detail", args=[folder.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["document_count"], 1)
