import logging

from celery import shared_task

from .models import Mailbox

log = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def sync_mailbox_task(self, mailbox_id):
    from .mail import sync_mailbox

    mb = Mailbox.objects.select_related("owner").filter(pk=mailbox_id).first()
    if not mb:
        return 0
    try:
        return sync_mailbox(mb)
    except Exception as e:  # noqa: BLE001 - error already saved on mailbox.last_error
        log.warning("Mailbox %s sync failed: %s", mb.username, e)
        return 0


@shared_task
def sync_all_mailboxes():
    ids = list(Mailbox.objects.filter(is_active=True).values_list("id", flat=True))
    for mailbox_id in ids:
        sync_mailbox_task.delay(mailbox_id)
    return len(ids)
