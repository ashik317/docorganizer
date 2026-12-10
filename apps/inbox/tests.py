import io
import shutil
import tempfile
from email.message import EmailMessage as PyEmail
from unittest import mock

import docx
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.documents.models import Document, Folder

from .mail import clean_subject
from .models import EmailMessage, Mailbox
from .tasks import sync_all_mailboxes

MEDIA = tempfile.mkdtemp()


def make_email(i, sender=("Amazon", "orders@amazon.com"), subject="Your invoice", attach=False):
    m = PyEmail()
    m["From"] = f"{sender[0]} <{sender[1]}>"
    m["To"] = "me@x.com"
    m["Subject"] = subject
    m["Message-ID"] = f"<id{i}@test>"
    m["Date"] = "Thu, 10 Dec 2026 10:00:00 +0600"
    m.set_content(f"Hello {i}")
    if attach:
        d = docx.Document()
        d.add_paragraph("INVOICE #1 Total: $50.00")
        buf = io.BytesIO()
        d.save(buf)
        m.add_attachment(
            buf.getvalue(),
            maintype="application",
            subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename="inv.docx",
        )
    return m.as_bytes()


@override_settings(MEDIA_ROOT=MEDIA, ANTHROPIC_API_KEY="")
class InboxApiTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("o@x.com", "pw-Str0ng!", is_email_verified=True)
        self.client.force_authenticate(self.user)

    def test_clean_subject(self):
        self.assertEqual(clean_subject("Re: Fwd: RE: Project update"), "Project update")

    def test_mailbox_connect_password_encrypted_and_hidden(self):
        r = self.client.put(reverse("api-mailbox"), {"username": "me@gmail.com", "password": "app-pass"})
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotIn("password", r.data)
        self.assertTrue(r.data["has_password"])
        mb = Mailbox.objects.get()
        self.assertNotIn("app-pass", mb.password_encrypted)
        self.assertEqual(mb.get_password(), "app-pass")
        r = self.client.patch(reverse("api-mailbox"), {"group_by": "subject"})
        self.assertEqual(r.data["group_by"], "subject")
        self.assertEqual(Mailbox.objects.get().get_password(), "app-pass")

    def test_mailbox_requires_password_first_time(self):
        r = self.client.put(reverse("api-mailbox"), {"username": "me@gmail.com"})
        self.assertEqual(r.status_code, 400)

    def test_eml_import_groups_into_folders(self):
        files = [SimpleUploadedFile(f"{i}.eml", make_email(i, attach=(i == 0))) for i in range(3)]
        files.append(SimpleUploadedFile("j.eml", make_email(9, sender=("John", "john@acme.io"), subject="Lunch?")))
        r = self.client.post(reverse("api-email-import"), {"files": files, "group_by": "sender"}, format="multipart")
        self.assertEqual(r.data["imported"], 4)
        self.assertEqual(sorted(Folder.objects.values_list("name", flat=True)), ["Amazon", "John"])
        att = Document.objects.get(source="email")
        self.assertEqual(att.category, "invoice")
        self.assertIn("sender/amazon/", att.file.name)
        r = self.client.get(reverse("api-email-list"), {"search": "invoice"})
        self.assertEqual(r.data["count"], 3)
        em = EmailMessage.objects.get(message_id="<id0@test>")
        r = self.client.get(reverse("api-email-detail", args=[em.pk]))
        self.assertEqual(len(r.data["attachments"]), 1)

    def test_imap_sync_and_beat_task(self):
        raws = [make_email(i, subject="Re: Weekly report") for i in range(5)]

        class FakeIMAP:
            def __init__(self, *a, **k):
                pass

            def login(self, u, p):
                assert p == "secret"

            def select(self, *a, **k):
                return ("OK", [b"5"])

            def uid(self, cmd, *args):
                if cmd == "search":
                    return ("OK", [b"1 2 3 4 5"])
                return ("OK", [(b"x", raws[int(args[0]) - 1]), b")"])

            def logout(self):
                pass

        mb = Mailbox(owner=self.user, username="me@x.com", group_by="subject")
        mb.set_password("secret")
        mb.save()
        with mock.patch("imaplib.IMAP4_SSL", FakeIMAP):
            self.assertEqual(sync_all_mailboxes.delay().get(), 1)
            self.assertEqual(EmailMessage.objects.count(), 5)
            sync_all_mailboxes.delay()  # second run: no duplicates
        self.assertEqual(EmailMessage.objects.count(), 5)
        self.assertEqual(Folder.objects.get().name, "Weekly report")
        self.assertEqual(Mailbox.objects.get().last_uid, 5)

    def test_raw_eml_download_owner_only(self):
        self.client.post(
            reverse("api-email-import"), {"files": [SimpleUploadedFile("a.eml", make_email(1))]}, format="multipart"
        )
        em = EmailMessage.objects.get()
        r = self.client.get(reverse("api-email-raw", args=[em.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Subject:", b"".join(r.streaming_content))
        other = User.objects.create_user("other@x.com", "pw-Str0ng!", is_email_verified=True)
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(reverse("api-email-raw", args=[em.pk])).status_code, 404)
