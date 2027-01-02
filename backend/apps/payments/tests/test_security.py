"""
Security and money-correctness tests for the payment flows.

These cover the holes found in review: client-chosen prices, a public mock
confirm endpoint, unsigned webhooks, double settlement, and withdrawals that
were recorded without any transfer.
"""
from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
import razorpay
from django.urls import Resolver404, resolve
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.payments.models import Transaction
from apps.services.models import ServiceQuote, ServiceRequest
from apps.users.models import CustomUser, ServiceBooker, ServiceProvider

RZP_SETTINGS = dict(
    RAZORPAY_KEY_ID="rzp_test_key",
    RAZORPAY_KEY_SECRET="test_secret_value",
    RAZORPAY_WEBHOOK_SECRET="webhook_secret_value",
    PLATFORM_COMMISSION_RATE="0.20",
)


@pytest.fixture(autouse=True)
def no_external_notifications():
    """Request creation fires email/SMS signals; keep tests offline."""
    with patch("apps.services.signals.send_service_request_email"), \
         patch("apps.services.signals.sms_service"):
        yield


@pytest.fixture
def booker(db):
    user = CustomUser.objects.create_user(username="cust", email="c@x.com", password="p")
    ServiceBooker.objects.create(user=user)
    return user


@pytest.fixture
def other_booker(db):
    user = CustomUser.objects.create_user(username="other", email="o@x.com", password="p")
    ServiceBooker.objects.create(user=user)
    return user


@pytest.fixture
def provider_user(db):
    user = CustomUser.objects.create_user(
        username="prov", email="p@x.com", password="p", is_service_provider=True
    )
    ServiceProvider.objects.create(
        user=user, is_verified=True, is_available=True,
        latitude="12.9716", longitude="77.5946",
        bank_account_number="1234567890", bank_ifsc_code="HDFC0000123",
    )
    return user


@pytest.fixture
def request_with_quote(booker, provider_user):
    sr = ServiceRequest.objects.create(
        booker=booker, provider=provider_user, service_type="TOWING",
        latitude="12.9716", longitude="77.5946", status="DISPATCHED",
    )
    ServiceQuote.objects.create(
        request=sr, base_price=Decimal("400.00"), distance_km=Decimal("2.00"),
        time_estimate_minutes=30, dynamic_total=Decimal("500.00"),
        valid_until=timezone.now() + timedelta(hours=1), status="ACCEPTED",
    )
    return sr


def _client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


def _fake_razorpay():
    fake = MagicMock()
    fake.order.create.return_value = {"id": "order_NEW1"}
    return fake


# --- routing -------------------------------------------------------------

def test_mock_confirm_endpoint_is_not_routed():
    with pytest.raises(Resolver404):
        resolve("/api/v1/payments/confirm/")


# --- order creation ------------------------------------------------------

@override_settings(**RZP_SETTINGS)
def test_create_order_ignores_client_amount(booker, request_with_quote):
    fake = _fake_razorpay()
    with patch("apps.payments.views._razorpay_client", return_value=fake):
        resp = _client(booker).post(
            "/api/v1/payments/create-order/",
            {"service_request_id": request_with_quote.id, "amount": 1},
            format="json",
        )
    assert resp.status_code == 200
    assert resp.data["amount"] == 500.0
    assert fake.order.create.call_args.kwargs["data"]["amount"] == 50000  # paise, from the quote
    assert "key_secret" not in resp.data and "test_secret_value" not in str(resp.data)


@override_settings(**RZP_SETTINGS)
def test_other_customer_cannot_start_payment(other_booker, request_with_quote):
    with patch("apps.payments.views._razorpay_client", return_value=_fake_razorpay()):
        resp = _client(other_booker).post(
            "/api/v1/payments/create-order/",
            {"service_request_id": request_with_quote.id}, format="json",
        )
    assert resp.status_code == 404


@override_settings(**RZP_SETTINGS)
def test_payment_requires_an_accepted_quote(booker, provider_user):
    sr = ServiceRequest.objects.create(
        booker=booker, provider=provider_user, service_type="TOWING",
        latitude="12.9716", longitude="77.5946", status="DISPATCHED",
    )
    with patch("apps.payments.views._razorpay_client", return_value=_fake_razorpay()):
        resp = _client(booker).post(
            "/api/v1/payments/create-order/", {"service_request_id": sr.id}, format="json",
        )
    assert resp.status_code == 400


# --- checkout verification -----------------------------------------------

def _pending_tx(request_with_quote, order_id="order_NEW1"):
    return Transaction.objects.create(
        service_request=request_with_quote,
        booker=request_with_quote.booker.servicebooker,
        provider=request_with_quote.provider.serviceprovider,
        amount=Decimal("500.00"), razorpay_order_id=order_id, status="PENDING",
    )


VERIFY_BODY = lambda tx_id: {  # noqa: E731
    "payment_id": tx_id, "razorpay_order_id": "order_NEW1",
    "razorpay_payment_id": "pay_1", "razorpay_signature": "sig",
}


@override_settings(**RZP_SETTINGS)
def test_verify_rejects_bad_signature(booker, request_with_quote):
    tx = _pending_tx(request_with_quote)
    fake = _fake_razorpay()
    fake.utility.verify_payment_signature.side_effect = razorpay.errors.SignatureVerificationError("bad", None)
    with patch("apps.payments.views._razorpay_client", return_value=fake):
        resp = _client(booker).post("/api/v1/payments/verify/", VERIFY_BODY(tx.id), format="json")
    assert resp.status_code == 400
    tx.refresh_from_db()
    assert tx.status == "PENDING"


@override_settings(**RZP_SETTINGS)
def test_verify_marks_paid_once_and_splits_money(booker, request_with_quote):
    tx = _pending_tx(request_with_quote)
    fake = _fake_razorpay()
    fake.payment.fetch.return_value = {"order_id": "order_NEW1", "status": "captured", "amount": 50000}
    with patch("apps.payments.views._razorpay_client", return_value=fake):
        first = _client(booker).post("/api/v1/payments/verify/", VERIFY_BODY(tx.id), format="json")
        second = _client(booker).post("/api/v1/payments/verify/", VERIFY_BODY(tx.id), format="json")
    assert first.status_code == 200 and second.status_code == 200
    tx.refresh_from_db()
    assert tx.status == "SUCCESS"
    assert tx.platform_commission == Decimal("100.00")
    assert tx.provider_payout_amount == Decimal("400.00")


@override_settings(**RZP_SETTINGS)
def test_verify_rejects_gateway_amount_mismatch(booker, request_with_quote):
    tx = _pending_tx(request_with_quote)
    fake = _fake_razorpay()
    fake.payment.fetch.return_value = {"order_id": "order_NEW1", "status": "captured", "amount": 100}
    with patch("apps.payments.views._razorpay_client", return_value=fake):
        resp = _client(booker).post("/api/v1/payments/verify/", VERIFY_BODY(tx.id), format="json")
    assert resp.status_code == 400
    tx.refresh_from_db()
    assert tx.status == "PENDING"


# --- webhook ---------------------------------------------------------------

def _captured_event(order_id="order_NEW1", amount=50000):
    return {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": "pay_9", "order_id": order_id, "amount": amount, "status": "captured"}}}}


@override_settings(**RZP_SETTINGS)
def test_webhook_rejects_forged_signature(request_with_quote):
    _pending_tx(request_with_quote)
    fake = MagicMock()
    fake.utility.verify_webhook_signature.side_effect = razorpay.errors.SignatureVerificationError("bad", None)
    with patch("razorpay.Client", return_value=fake):
        resp = APIClient().post("/api/v1/payments/webhook/razorpay/", _captured_event(),
                                format="json", HTTP_X_RAZORPAY_SIGNATURE="forged")
    assert resp.status_code == 400
    assert Transaction.objects.get().status == "PENDING"


@override_settings(**RZP_SETTINGS)
def test_webhook_settles_once_even_when_replayed(request_with_quote):
    _pending_tx(request_with_quote)
    with patch("razorpay.Client") as client_cls:
        client_cls.return_value.utility.verify_webhook_signature.return_value = None
        c = APIClient()
        for _ in range(2):
            resp = c.post("/api/v1/payments/webhook/razorpay/", _captured_event(),
                          format="json", HTTP_X_RAZORPAY_SIGNATURE="ok")
            assert resp.status_code == 200
    tx = Transaction.objects.get()
    assert tx.status == "SUCCESS"
    assert tx.provider_payout_amount == Decimal("400.00")


@override_settings(**{**RZP_SETTINGS, "RAZORPAY_WEBHOOK_SECRET": None})
def test_webhook_refuses_when_secret_missing(request_with_quote):
    resp = APIClient().post("/api/v1/payments/webhook/razorpay/", _captured_event(),
                            format="json", HTTP_X_RAZORPAY_SIGNATURE="x")
    assert resp.status_code == 503


# --- payouts ---------------------------------------------------------------

@override_settings(**RZP_SETTINGS)
def test_withdrawal_refused_without_gateway_and_ledger_untouched(booker, provider_user, request_with_quote):
    tx = _pending_tx(request_with_quote)
    tx.status = "SUCCESS"
    tx.provider_payout_amount = Decimal("375.00")
    tx.save()

    resp = _client(provider_user).post("/api/v1/payments/payout/initiate/", {}, format="json")
    assert resp.status_code == 503
    tx.refresh_from_db()
    assert tx.settled is False
    assert Transaction.objects.filter(provider=provider_user.serviceprovider).count() == 1


@override_settings(**RZP_SETTINGS)
def test_withdrawal_needs_bank_details(provider_user):
    ServiceProvider.objects.filter(pk=provider_user.pk).update(bank_account_number=None)
    resp = _client(provider_user).post("/api/v1/payments/payout/initiate/", {}, format="json")
    assert resp.status_code == 400


@override_settings(**RZP_SETTINGS)
def test_withdrawal_success_settles_credits_and_records_debit(provider_user, request_with_quote):
    tx = _pending_tx(request_with_quote)
    tx.status = "SUCCESS"
    tx.provider_payout_amount = Decimal("375.00")
    tx.save()

    with patch("apps.payments.views.PayoutGateway") as gateway:
        resp = _client(provider_user).post("/api/v1/payments/payout/initiate/", {}, format="json")
    assert resp.status_code == 200
    gateway.return_value.transfer.assert_called_once()
    tx.refresh_from_db()
    assert tx.settled is True
    debit = Transaction.objects.get(provider_payout_amount=Decimal("-375.00"))
    assert debit.status == "SUCCESS"


@override_settings(**RZP_SETTINGS)
def test_withdrawal_gateway_error_releases_balance(provider_user, request_with_quote):
    tx = _pending_tx(request_with_quote)
    tx.status = "SUCCESS"
    tx.provider_payout_amount = Decimal("375.00")
    tx.save()

    with patch("apps.payments.views.PayoutGateway") as gateway:
        gateway.return_value.transfer.side_effect = RuntimeError("bank down")
        resp = _client(provider_user).post("/api/v1/payments/payout/initiate/", {}, format="json")
    assert resp.status_code == 502
    tx.refresh_from_db()
    assert tx.settled is False  # money is withdrawable again
    assert Transaction.objects.get(provider_payout_amount=Decimal("-375.00")).status == "FAILED"


@override_settings(**RZP_SETTINGS)
def test_newer_pending_final_fare_blocks_paying_old_quote(booker, request_with_quote):
    # Provider finalizes a higher fare: the same quote goes back to PENDING.
    quote = request_with_quote.quotes.get()
    quote.dynamic_total = Decimal("900.00")
    quote.status = "PENDING"
    quote.is_final = True
    quote.save()
    with patch("apps.payments.views._razorpay_client", return_value=_fake_razorpay()):
        resp = _client(booker).post("/api/v1/payments/create-order/",
                                    {"service_request_id": request_with_quote.pk}, format="json")
    assert resp.status_code == 400


def test_provider_cannot_accept_quote_for_customer(provider_user, request_with_quote):
    quote = request_with_quote.quotes.get()
    quote.status = "PENDING"
    quote.save()
    resp = _client(provider_user).post(f"/api/v1/services/quotes/{quote.pk}/accept/")
    assert resp.status_code == 403


def test_accepting_final_fare_does_not_complete_unpaid_job(booker, request_with_quote):
    quote = request_with_quote.quotes.get()
    quote.status = "PENDING"
    quote.is_final = True
    quote.save()
    resp = _client(booker).post(f"/api/v1/services/quotes/{quote.pk}/accept/")
    assert resp.status_code == 200
    request_with_quote.refresh_from_db()
    assert request_with_quote.status != "COMPLETED"
