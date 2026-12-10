from django.core.management.base import BaseCommand

from apps.inbox.mail import sync_mailbox
from apps.inbox.models import Mailbox


class Command(BaseCommand):
    help = "Fetch new emails from all active mailboxes and file them into folders"

    def handle(self, *args, **options):
        for mb in Mailbox.objects.filter(is_active=True).select_related("owner"):
            try:
                n = sync_mailbox(mb)
                self.stdout.write(self.style.SUCCESS(f"{mb.username}: {n} new email(s)"))
            except Exception as e:  # noqa: BLE001
                self.stdout.write(self.style.ERROR(f"{mb.username}: {e}"))
