from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView

from apps.documents.models import Automation

from ..permissions import OwnedQuerysetMixin
from ..serializers.automations import AutomationSerializer


class AutomationListCreateAPIView(OwnedQuerysetMixin, ListCreateAPIView):
    queryset = Automation.objects.all()
    serializer_class = AutomationSerializer
    search_fields = ["name"]


class AutomationRetrieveUpdateDestroyAPIView(OwnedQuerysetMixin, RetrieveUpdateDestroyAPIView):
    queryset = Automation.objects.all()
    serializer_class = AutomationSerializer
