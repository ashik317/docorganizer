import email
import hashlib
import imaplib
import logging
import re
from datetime import timedelta
from email import policy
from email.utils import parseaddr, parsedate_to_datetime

from django.core.files.base import ContentFile
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.text import slugify

from apps.documents.models import Document, Folder
from apps.documents.tasks import process_document

from .models import EmailMessage

log = logging.getLogger(__name__)

SUPPORTED_ATTACHMENTS = {"pdf", "docx", "txt", "md", "csv"}
MAX_PER_SYNC = 300  # safety cap per run (you get ~100/day, so plenty)
FIRST_SYNC_DAYS = 7  # on first connect, import the last 7 days

_PREFIX = re.compile(r"^\s*((re|fw|fwd|aw|sv|antw)\s*(\[\d+\])?\s*:\s*)+", re.I)


def clean_subject(subject):
    s = _PREFIX.sub("", subject or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:120] or "(no subject)"


def folder_name_for(group_by, sender_name, sender_email, subject):
    if group_by == "domain":
        return (sender_email.split("@")[-1] if "@" in sender_email else sender_email).lower() or "unknown"
    if group_by == "subject":
        return clean_subject(subject)
    # sender: display name, fall back to the part before @
    return sender_name.strip().strip('"') or sender_email.split("@")[0] or "Unknown sender"


def _body_text(msg):
    part = msg.get_body(preferencelist=("plain", "html"))
    if not part:
        return ""
    try:
        content = part.get_content()
    except Exception:  # noqa: BLE001 - bad encodings happen in real mail
        content = part.get_payload(decode=True).decode("utf-8", "ignore") if part.get_payload(decode=True) else ""
    if part.get_content_type() == "text/html":
        content = strip_tags(content)
    return content.strip()


def store_email(user, raw_bytes, group_by="sender", auto_process=True):
    msg = email.message_from_bytes(raw_bytes, policy=policy.default)

    sender_name, sender_email = parseaddr(str(msg.get("From", "")))
    subject = str(msg.get("Subject", "") or "")
    message_id = str(msg.get("Message-ID", "") or "").strip() or f"no-id-{hashlib.sha256(raw_bytes).hexdigest()}"

    if EmailMessage.objects.filter(owner=user, message_id=message_id).exists():
        return None  # already imported

    try:
        received = parsedate_to_datetime(str(msg.get("Date")))
        if timezone.is_naive(received):
            received = timezone.make_aware(received)
    except (TypeError, ValueError):
        received = timezone.now()

    kind = group_by if group_by in ("sender", "domain", "subject") else "sender"
    folder = Folder.get_or_make(user, kind, folder_name_for(kind, sender_name, sender_email, subject))

    em = EmailMessage(
        owner=user,
        folder=folder,
        message_id=message_id[:500],
        sender_name=sender_name[:255],
        sender_email=sender_email[:255],
        subject=subject[:500],
        body=_body_text(msg),
        received_at=received,
    )
    stamp = received.strftime("%Y-%m-%d_%H%M")
    em.raw_file.save(
        f"{stamp}_{slugify(clean_subject(subject))[:60] or 'email'}.eml", ContentFile(raw_bytes), save=False
    )
    em.save()

    # Attachments -> Documents in the same folder, then AI processes them in the background
    for part in msg.iter_attachments():
        filename = part.get_filename()
        if not filename:
            continue
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext not in SUPPORTED_ATTACHMENTS:
            continue
        doc = Document(owner=user, title=filename[:255], folder=folder, email=em, source="email")
        doc.file.save(f"{stamp}_{filename}", ContentFile(part.get_payload(decode=True) or b""), save=False)
        doc.save()
        if auto_process:
            process_document.delay(doc.pk, move_to_category_folder=False)
    return em


def sync_mailbox(mailbox):
    user = mailbox.owner
    imported = 0
    conn = imaplib.IMAP4_SSL(mailbox.imap_host, mailbox.imap_port, timeout=60)
    try:
        conn.login(mailbox.username, mailbox.get_password())
        conn.select(f'"{mailbox.mail_folder}"', readonly=True)  # readonly: we never change your mailbox

        if mailbox.last_uid:
            typ, data = conn.uid("search", None, f"UID {mailbox.last_uid + 1}:*")
        else:
            since = (timezone.now() - timedelta(days=FIRST_SYNC_DAYS)).strftime("%d-%b-%Y")
            typ, data = conn.uid("search", None, f"SINCE {since}")
        uids = [int(u) for u in (data[0] or b"").split() if int(u) > mailbox.last_uid][:MAX_PER_SYNC]

        for uid in uids:
            typ, msg_data = conn.uid("fetch", str(uid), "(BODY.PEEK[])")  # PEEK = don't mark as read
            raw = next((p[1] for p in msg_data if isinstance(p, tuple)), None)
            if raw and store_email(user, raw, mailbox.group_by, mailbox.auto_process_attachments):
                imported += 1
            mailbox.last_uid = uid
        mailbox.last_error = ""
    except Exception as e:  # noqa: BLE001
        mailbox.last_error = str(e)[:1000]
        raise
    finally:
        mailbox.last_synced_at = timezone.now()
        mailbox.save(update_fields=["last_uid", "last_synced_at", "last_error"])
        try:
            conn.logout()
        except Exception:  # noqa: BLE001
            pass
    return imported
