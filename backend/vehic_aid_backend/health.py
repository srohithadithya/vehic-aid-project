"""Liveness and readiness probe. Used by container health checks and the load balancer."""
from django.db import connection
from django.http import JsonResponse


def healthz(request):
    try:
        connection.ensure_connection()
        database = "ok"
    except Exception:  # noqa: BLE001
        database = "unavailable"
    healthy = database == "ok"
    return JsonResponse(
        {"status": "ok" if healthy else "degraded", "database": database},
        status=200 if healthy else 503,
    )
