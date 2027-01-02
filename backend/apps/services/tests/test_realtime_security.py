"""WebSocket access rules and dispatch race safety."""
import asyncio
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from channels.layers import InMemoryChannelLayer
from channels.testing import WebsocketCommunicator
from django.test import override_settings
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.services.consumers import ServiceTrackingConsumer
from apps.services.dispatch_logic import find_nearest_available_provider
from apps.services.models import ServiceQuote, ServiceRequest
from apps.users.models import CustomUser, ServiceBooker, ServiceProvider

CHANNELS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


@pytest.fixture(autouse=True)
def no_external_notifications():
    with patch("apps.services.signals.send_service_request_email"), \
         patch("apps.services.signals.sms_service"):
        yield


@pytest.fixture
def people(db):
    booker = CustomUser.objects.create_user(username="b1", email="b1@x.com", password="p")
    ServiceBooker.objects.create(user=booker)
    provider = CustomUser.objects.create_user(username="p1", email="p1@x.com", password="p",
                                              is_service_provider=True)
    ServiceProvider.objects.create(user=provider, is_verified=True, is_available=True,
                                   latitude="12.9716", longitude="77.5946")
    stranger = CustomUser.objects.create_user(username="s1", email="s1@x.com", password="p")
    return booker, provider, stranger


def _request(booker, provider=None, status="PENDING_DISPATCH"):
    return ServiceRequest.objects.create(
        booker=booker, provider=provider, service_type="TOWING",
        latitude="12.9716", longitude="77.5946", status=status,
    )


def _connect(request_id, token=None):
    consumer = ServiceTrackingConsumer.as_asgi()

    async def app(scope, receive, send):
        scope["url_route"] = {"kwargs": {"request_id": str(request_id)}}
        await consumer(scope, receive, send)

    path = f"/ws/service/{request_id}/" + (f"?token={token}" if token else "")
    return WebsocketCommunicator(app, path)


@pytest.mark.django_db(transaction=True)
@override_settings(CHANNEL_LAYERS=CHANNELS)
def test_websocket_rejects_missing_token(people):
    booker, provider, _ = people
    sr = _request(booker, provider, status="DISPATCHED")

    async def run():
        comm = _connect(sr.id)
        connected, code = await comm.connect()
        return connected, code

    connected, code = asyncio.run(run())
    assert connected is False
    assert code == 4401 or code is None  # closed before accept


@pytest.mark.django_db(transaction=True)
@override_settings(CHANNEL_LAYERS=CHANNELS)
def test_websocket_rejects_user_who_is_not_on_the_job(people):
    booker, provider, stranger = people
    sr = _request(booker, provider, status="DISPATCHED")
    token = str(AccessToken.for_user(stranger))

    async def run():
        comm = _connect(sr.id, token)
        connected, _ = await comm.connect()
        return connected

    assert asyncio.run(run()) is False


@pytest.mark.django_db(transaction=True)
@override_settings(CHANNEL_LAYERS=CHANNELS)
def test_customer_is_read_only_and_provider_can_broadcast(people):
    booker, provider, _ = people
    sr = _request(booker, provider, status="DISPATCHED")

    async def run():
        customer = _connect(sr.id, str(AccessToken.for_user(booker)))
        ok, _ = await customer.connect()
        assert ok
        await customer.send_json_to({"type": "provider_location", "latitude": 1, "longitude": 2})
        assert await customer.receive_nothing(timeout=0.2)

        prov = _connect(sr.id, str(AccessToken.for_user(provider)))
        ok, _ = await prov.connect()
        assert ok
        await prov.send_json_to({"type": "provider_location", "latitude": 12.9, "longitude": 77.6})
        msg = await customer.receive_json_from(timeout=1)
        assert msg["status"] == "LOCATION"
        assert msg["data"] == {"latitude": 12.9, "longitude": 77.6}

    asyncio.run(run())


@pytest.mark.django_db
def test_provider_with_active_job_is_not_offered_new_work(people):
    booker, provider, _ = people
    _request(booker, provider, status="SERVICE_IN_PROGRESS")  # provider is busy
    new_request = _request(booker)
    assert find_nearest_available_provider(new_request) is None


@pytest.mark.django_db
def test_idle_provider_is_offered_work(people):
    booker, provider, _ = people
    new_request = _request(booker)
    found = find_nearest_available_provider(new_request)
    assert found and found[0].pk == provider.pk
