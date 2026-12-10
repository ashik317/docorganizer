from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.inbox.models import Mailbox
from apps.inbox.tasks import sync_mailbox_task

from ..serializers.common import MessageSerializer
from ..serializers.mailbox import MailboxSerializer


class MailboxAPIView(RetrieveUpdateDestroyAPIView):
    serializer_class = MailboxSerializer

    def get_object(self):
        mb = Mailbox.objects.filter(owner=self.request.user).first()
        if mb:
            return mb
        if self.request.method == "PUT":
            return None  # PUT creates
        raise NotFound("No mailbox connected yet. PUT to connect one.")

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=kwargs.pop("partial", False))
        serializer.is_valid(raise_exception=True)
        serializer.save(owner=request.user)
        return Response(serializer.data, status=status.HTTP_200_OK if instance else status.HTTP_201_CREATED)


class MailboxSyncAPIView(GenericAPIView):
    serializer_class = MessageSerializer

    @extend_schema(request=None, responses={202: MessageSerializer})
    def post(self, request):
        mb = Mailbox.objects.filter(owner=request.user).first()
        if not mb:
            raise NotFound("No mailbox connected.")
        sync_mailbox_task.delay(mb.pk)
        return Response({"detail": "Sync started."}, status=status.HTTP_202_ACCEPTED)
