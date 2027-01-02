"""
Live tracking for a service request.

Access rules
------------
* The connection must present a valid JWT access token, either in the
  Authorization header or as ?token= in the query string.
* Only the request's booker (customer) or its assigned provider may join the room.
* Only the assigned provider may broadcast a location; everyone else is read-only.
"""
import json
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.services.models import ServiceRequest

CLOSE_UNAUTHENTICATED = 4401
CLOSE_FORBIDDEN = 4403
CLOSE_BAD_REQUEST = 4400


class ServiceTrackingConsumer(AsyncWebsocketConsumer):

    async def connect(self):
        try:
            self.request_id = int(self.scope["url_route"]["kwargs"]["request_id"])
        except (KeyError, TypeError, ValueError):
            await self.close(code=CLOSE_BAD_REQUEST)
            return

        self.user = await self._authenticate()
        if self.user is None:
            await self.close(code=CLOSE_UNAUTHENTICATED)
            return

        self.role = await self._role_for_user()
        if self.role is None:
            await self.close(code=CLOSE_FORBIDDEN)
            return

        self.room_group_name = f"service_{self.request_id}"
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "room_group_name"):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        try:
            payload = json.loads(text_data or "")
        except (TypeError, ValueError):
            return

        if payload.get("type") != "provider_location":
            return
        if self.role != "provider":
            return  # customers are read-only

        try:
            latitude = float(payload["latitude"])
            longitude = float(payload["longitude"])
        except (KeyError, TypeError, ValueError):
            return
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return

        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "status_update",
                "status": "LOCATION",
                "message": "location",
                "data": {"latitude": latitude, "longitude": longitude},
            },
        )

    async def status_update(self, event):
        await self.send(text_data=json.dumps({
            "status": event.get("status", "UPDATE"),
            "message": event.get("message", ""),
            "data": event.get("data", {}),
        }))

    # --- helpers -----------------------------------------------------------

    async def _authenticate(self):
        token = self._token_from_scope()
        if not token:
            return None
        return await self._user_from_token(token)

    def _token_from_scope(self):
        for name, value in self.scope.get("headers", []):
            if name == b"authorization" and value.startswith(b"Bearer "):
                return value[len(b"Bearer "):].decode()
        query = parse_qs(self.scope.get("query_string", b"").decode())
        values = query.get("token")
        return values[0] if values else None

    @database_sync_to_async
    def _user_from_token(self, token):
        try:
            user_id = AccessToken(token)["user_id"]
        except (TokenError, KeyError):
            return None
        return get_user_model().objects.filter(pk=user_id, is_active=True).first()

    @database_sync_to_async
    def _role_for_user(self):
        row = ServiceRequest.objects.filter(pk=self.request_id).values("booker_id", "provider_id").first()
        if row is None:
            return None
        if row["provider_id"] == self.user.pk:
            return "provider"
        if row["booker_id"] == self.user.pk:
            return "booker"
        return None
