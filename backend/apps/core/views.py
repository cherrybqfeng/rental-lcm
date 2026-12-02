from django.db import connection
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.response import Response

from . import docstore

VERSION = "1.0.0"


@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def healthz(request):
    """公开健康检查：不泄露版本细节给匿名者之外的信息，仅 status/db/mongo。"""
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        db = "ok"
    except Exception:
        db = "down"
    mongo = "ok" if docstore.ping() else "down"
    ok = db == "ok" and mongo == "ok"
    return Response({"status": "ok" if ok else "degraded", "db": db, "mongo": mongo,
                     "time": timezone.localtime().strftime("%Y-%m-%d %H:%M")}, status=200 if ok else 503)
