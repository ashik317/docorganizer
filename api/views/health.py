from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ..serializers.health import HealthSerializer


class HealthAPIView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = HealthSerializer

    @extend_schema(responses=HealthSerializer)
    def get(self, request):
        db, ch = "ok", "ok"
        try:
            connection.ensure_connection()
        except Exception:  # noqa: BLE001
            db = "error"
        try:
            cache.set("health", 1, 5)
            ch = "ok" if cache.get("health") == 1 else "error"
        except Exception:  # noqa: BLE001
            ch = "error"
        status = "ok" if db == ch == "ok" else "degraded"
        return Response({"status": status, "database": db, "cache": ch}, status=200 if status == "ok" else 503)
