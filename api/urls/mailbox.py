from django.urls import path

from ..views.mailbox import MailboxAPIView, MailboxSyncAPIView

urlpatterns = [
    path("", MailboxAPIView.as_view(), name="api-mailbox"),
    path("sync/", MailboxSyncAPIView.as_view(), name="api-mailbox-sync"),
]
