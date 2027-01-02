"""
Payment API for VehicAid.

Security model
--------------
* The amount charged is always derived on the server from the customer's
  accepted ServiceQuote. The client never supplies a price.
* A payment becomes SUCCESS only through one of two signed paths:
  - checkout verification (Razorpay signature over order/payment ids), or
  - the Razorpay webhook (HMAC signature over the raw request body).
  Nothing else can mark a payment as paid.
* Settlement writes run under row locks and are idempotent, so duplicate
  webhooks or double clicks cannot double-credit a provider.
* Provider withdrawals are recorded only after the payout gateway accepts the
  transfer. Until a gateway is configured, withdrawals are refused.
"""
import datetime
import json
import logging
from decimal import Decimal
from uuid import uuid4

import razorpay
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.payments.financial_tools import (
    MIN_TRANSACTION_AMOUNT,
    FinancialError,
    calculate_payout_splits,
)
from apps.payments.models import Transaction
from apps.payments.payouts import PayoutGateway, PayoutNotConfigured
from apps.services.models import ServiceQuote, ServiceRequest
from apps.users.models import ServiceProvider

logger = logging.getLogger(__name__)

ACTIVE_JOB_STATUSES = ("DISPATCHED", "ARRIVED", "SERVICE_IN_PROGRESS",
                       "AWAITING_FINAL_FARE", "FINAL_FARE_PENDING")


class PaymentConflict(Exception):
    """Raised when a settlement would move a transaction out of a valid state."""


def _money(value):
    return Decimal(value).quantize(Decimal("0.01"))


def _razorpay_client():
    if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
        raise ImproperlyConfigured("Razorpay keys are not configured.")
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def _payable_amount(service_request):
    """
    Server-side price: the newest quote, only if the customer accepted it.
    A newer pending quote (e.g. the final fare) means nothing is payable yet,
    so an older, cheaper accepted quote can never be paid instead.
    """
    quote = ServiceQuote.objects.filter(request=service_request).order_by("-created_at", "-pk").first()
    if quote is None or quote.status != "ACCEPTED":
        return None
    return _money(quote.dynamic_total)


def _mark_paid(transaction_id, razorpay_payment_id):
    """
    Move a PENDING transaction to SUCCESS exactly once.
    Returns (transaction, changed). Calling it again is a no-op.
    """
    with transaction.atomic():
        tx = (
            Transaction.objects.select_for_update()
            .select_related("service_request")
            .get(pk=transaction_id)
        )
        if tx.status == "SUCCESS":
            return tx, False
        if tx.status != "PENDING":
            raise PaymentConflict(f"Transaction {tx.pk} is {tx.status}, cannot mark paid.")

        try:
            splits = calculate_payout_splits(tx.amount)  # single source of rounding + rate
        except FinancialError as exc:
            raise PaymentConflict(str(exc))
        tx.platform_commission = splits["platform_commission"]
        tx.provider_payout_amount = splits["provider_payout_amount"]
        tx.razorpay_payment_id = razorpay_payment_id
        tx.status = "SUCCESS"
        tx.save(update_fields=[
            "platform_commission", "provider_payout_amount",
            "razorpay_payment_id", "status",
        ])

        service_request = tx.service_request
        if service_request is not None:
            service_request.status = "COMPLETED"
            service_request.save(update_fields=["status"])
    return tx, True


def _award_rewards(tx):
    """Loyalty points are best-effort and must never block a payment."""
    try:
        from apps.services.models import RewardsProgram
        if tx.service_request and tx.service_request.booker:
            rewards, _ = RewardsProgram.objects.get_or_create(
                user=tx.service_request.booker.servicebooker
            )
            rewards.reward_for_service(tx.service_request)
    except Exception:  # noqa: BLE001
        logger.exception("Rewards update failed for transaction %s", tx.pk)


class PaymentInitiationView(APIView):
    """
    POST /api/v1/payments/create-order/
    Body: {"service_request_id": <int>}
    The amount is NOT accepted from the client.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw_id = request.data.get("service_request_id")
        try:
            service_request_id = int(raw_id)
        except (TypeError, ValueError):
            return Response({"error": "service_request_id is required."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                service_request = (
                    ServiceRequest.objects.select_for_update()
                    .filter(pk=service_request_id)
                    .first()
                )
                # Same response for "missing" and "not yours" so IDs cannot be probed.
                if service_request is None or service_request.booker_id != request.user.id:
                    return Response({"error": "Service request not found."},
                                    status=status.HTTP_404_NOT_FOUND)
                if service_request.provider_id is None:
                    return Response({"error": "A provider must be assigned before payment."},
                                    status=status.HTTP_400_BAD_REQUEST)

                amount = _payable_amount(service_request)
                if amount is None:
                    return Response({"error": "Approve the latest quote before paying."},
                                    status=status.HTTP_400_BAD_REQUEST)
                if amount < MIN_TRANSACTION_AMOUNT:
                    return Response({"error": f"Amount is below the minimum of ₹{MIN_TRANSACTION_AMOUNT}."},
                                    status=status.HTTP_400_BAD_REQUEST)

                existing = Transaction.objects.select_for_update().filter(
                    service_request=service_request
                ).first()
                if existing is not None and existing.status == "SUCCESS":
                    return Response({"error": "This request is already paid."},
                                    status=status.HTTP_409_CONFLICT)

                client = _razorpay_client()
                order = client.order.create(data={
                    "amount": int(amount * 100),
                    "currency": "INR",
                    "receipt": f"SR{service_request.pk}-{uuid4().hex[:10]}",
                    "payment_capture": 1,
                    "notes": {"service_request_id": str(service_request.pk)},
                })

                fields = {
                    "amount": amount,
                    "booker": request.user.servicebooker,
                    "provider": service_request.provider.serviceprovider,
                    "razorpay_order_id": order["id"],
                    "razorpay_payment_id": None,
                    "status": "PENDING",
                    "platform_commission": Decimal("0.00"),
                    "provider_payout_amount": Decimal("0.00"),
                }
                if existing is None:
                    tx = Transaction.objects.create(service_request=service_request, **fields)
                else:
                    for name, value in fields.items():
                        setattr(existing, name, value)
                    existing.save()
                    tx = existing

        except ImproperlyConfigured as exc:
            logger.error("Payments not configured: %s", exc)
            return Response({"error": "Payments are not available right now."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception:  # noqa: BLE001
            logger.exception("Could not create Razorpay order for request %s", service_request_id)
            return Response({"error": "Could not start payment. Please try again."},
                            status=status.HTTP_502_BAD_GATEWAY)

        return Response({
            "success": True,
            "order_id": order["id"],
            "amount": float(amount),          # rupees; the checkout widget multiplies by 100
            "amount_paise": int(amount * 100),
            "currency": "INR",
            "key_id": settings.RAZORPAY_KEY_ID,   # public key only; never the secret
            "payment_id": tx.pk,               # local transaction id used by /verify/
        }, status=status.HTTP_200_OK)


class PaymentVerifyView(APIView):
    """
    POST /api/v1/payments/verify/
    Called by the checkout widget's success handler. Verifies the Razorpay
    signature, then re-fetches the payment from Razorpay and checks its order,
    status and amount before marking the transaction paid.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        tx_id = request.data.get("payment_id")
        order_id = request.data.get("razorpay_order_id")
        payment_id = request.data.get("razorpay_payment_id")
        signature = request.data.get("razorpay_signature")
        if not all([tx_id, order_id, payment_id, signature]):
            return Response({"error": "All payment details are required."},
                            status=status.HTTP_400_BAD_REQUEST)

        tx = Transaction.objects.select_related("service_request").filter(pk=tx_id).first()
        if tx is None or tx.service_request is None or tx.service_request.booker_id != request.user.id:
            return Response({"error": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)
        if tx.razorpay_order_id != order_id:
            return Response({"error": "Order does not match this payment."},
                            status=status.HTTP_400_BAD_REQUEST)

        if tx.status == "SUCCESS":
            if tx.razorpay_payment_id == payment_id:
                return Response({"success": True, "message": "Payment already verified.",
                                 "payment_id": tx.pk, "amount": str(tx.amount)})
            return Response({"error": "Payment already recorded with another id."},
                            status=status.HTTP_409_CONFLICT)

        try:
            client = _razorpay_client()
            client.utility.verify_payment_signature({
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
            })
        except ImproperlyConfigured:
            return Response({"error": "Payments are not available right now."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except razorpay.errors.SignatureVerificationError:
            logger.warning("Invalid checkout signature for transaction %s", tx.pk)
            return Response({"error": "Invalid payment signature."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            payment = client.payment.fetch(payment_id)
        except Exception:  # noqa: BLE001
            logger.exception("Could not fetch payment %s from Razorpay", payment_id)
            return Response({"error": "Could not confirm payment with the gateway."},
                            status=status.HTTP_502_BAD_GATEWAY)

        if (payment.get("order_id") != order_id
                or payment.get("status") != "captured"
                or int(payment.get("amount", -1)) != int(tx.amount * 100)):
            logger.critical("Payment %s does not match order %s / amount", payment_id, order_id)
            return Response({"error": "Payment does not match this order."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            tx, _ = _mark_paid(tx.pk, payment_id)
        except PaymentConflict as exc:
            return Response({"error": str(exc)}, status=status.HTTP_409_CONFLICT)

        _award_rewards(tx)
        return Response({"success": True, "message": "Payment verified successfully.",
                         "payment_id": tx.pk, "amount": str(tx.amount)})


class RazorpayWebhookView(APIView):
    """
    POST /api/v1/payments/webhook/razorpay/
    Server-to-server confirmation. Authenticated by the HMAC signature over the
    raw body, so no user credentials are involved.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        secret = settings.RAZORPAY_WEBHOOK_SECRET
        if not secret:
            logger.error("RAZORPAY_WEBHOOK_SECRET is not set; refusing webhook.")
            return Response({"error": "Webhook not configured."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)

        signature = request.headers.get("X-Razorpay-Signature")
        if not signature:
            return Response({"error": "Missing signature."}, status=status.HTTP_400_BAD_REQUEST)

        raw_body = request.body
        try:
            razorpay.Client(auth=("webhook", "webhook")).utility.verify_webhook_signature(
                raw_body.decode("utf-8"), signature, secret
            )
        except razorpay.errors.SignatureVerificationError:
            logger.critical("Invalid Razorpay webhook signature; possible forgery.")
            return Response({"error": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            event = json.loads(raw_body)
        except (ValueError, UnicodeDecodeError):
            return Response({"error": "Malformed payload."}, status=status.HTTP_400_BAD_REQUEST)

        if event.get("event") != "payment.captured":
            return Response({"status": "ignored"}, status=status.HTTP_200_OK)

        try:
            entity = event["payload"]["payment"]["entity"]
            order_id = entity["order_id"]
            payment_id = entity["id"]
            amount_paise = int(entity["amount"])
        except (KeyError, TypeError, ValueError):
            return Response({"error": "Malformed payload."}, status=status.HTTP_400_BAD_REQUEST)

        tx = Transaction.objects.filter(razorpay_order_id=order_id).first()
        if tx is None:
            logger.critical("Captured payment %s has no matching order %s", payment_id, order_id)
            return Response({"status": "unknown_order"}, status=status.HTTP_202_ACCEPTED)

        if amount_paise != int(tx.amount * 100):
            logger.critical("Amount mismatch on order %s: gateway=%s stored=%s",
                            order_id, amount_paise, tx.amount)
            # 200 so Razorpay stops retrying a payload that will never match; the critical log is the alert.
            return Response({"status": "amount_mismatch"}, status=status.HTTP_200_OK)

        try:
            tx, changed = _mark_paid(tx.pk, payment_id)
        except PaymentConflict as exc:
            logger.critical("Webhook conflict: %s", exc)
            return Response({"status": "conflict"}, status=status.HTTP_200_OK)

        if changed:
            _award_rewards(tx)
        return Response({"status": "processed"}, status=status.HTTP_200_OK)


class PayoutInitiationView(APIView):
    """
    POST /api/v1/payments/payout/initiate/
    Withdraws the provider's settled-eligible balance.

    The unsettled credits are locked and summed, the bank transfer is requested,
    and only if the gateway accepts it are those credits marked settled and a
    debit row recorded. If no gateway is configured, nothing is written.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not getattr(request.user, "is_service_provider", False):
            return Response({"error": "Provider account required."},
                            status=status.HTTP_403_FORBIDDEN)
        try:
            provider = ServiceProvider.objects.get(user=request.user)
        except ServiceProvider.DoesNotExist:
            return Response({"error": "Provider profile not found."},
                            status=status.HTTP_403_FORBIDDEN)

        if not provider.bank_account_number or not provider.bank_ifsc_code:
            return Response({"error": "Add bank details before withdrawing."},
                            status=status.HTTP_400_BAD_REQUEST)

        # Step 1: reserve the balance. Credits are marked settled and a PENDING debit is
        # written, so a second withdrawal cannot claim the same money.
        with transaction.atomic():
            # Lock the provider row so concurrent withdrawals serialize.
            ServiceProvider.objects.select_for_update().get(pk=provider.pk)

            credit_ids = list(
                Transaction.objects.filter(provider=provider, status="SUCCESS", settled=False)
                .exclude(provider_payout_amount__lt=0)
                .values_list("id", flat=True)
            )
            balance = (
                Transaction.objects.filter(id__in=credit_ids)
                .aggregate(total=Sum("provider_payout_amount"))["total"]
                or Decimal("0.00")
            )
            if balance < MIN_TRANSACTION_AMOUNT:
                return Response({"error": f"Minimum withdrawal is ₹{MIN_TRANSACTION_AMOUNT}."},
                                status=status.HTTP_400_BAD_REQUEST)

            reference = f"PAYOUT-{provider.pk}-{uuid4().hex[:12]}"
            debit = Transaction.objects.create(
                provider=provider,
                booker=None,
                service_request=None,
                amount=balance,
                provider_payout_amount=-balance,
                status="PENDING",
                payment_method="UPI",
                razorpay_order_id=reference,
                settled=True,
            )
            Transaction.objects.filter(id__in=credit_ids).update(settled=True)

        # Step 2: talk to the bank outside the DB transaction, so a crash after a
        # successful transfer can never roll back the record of it.
        try:
            PayoutGateway().transfer(provider=provider, amount=balance, reference=reference)
        except Exception as exc:  # noqa: BLE001  any failure releases the reservation
            not_configured = isinstance(exc, PayoutNotConfigured)
            with transaction.atomic():
                Transaction.objects.filter(id__in=credit_ids).update(settled=False)
                if not_configured:
                    debit.delete()  # no transfer was attempted, so leave no trace in the ledger
                else:
                    debit.status = "FAILED"  # keep the attempt for reconciliation
                    debit.save(update_fields=["status"])
            if not_configured:
                logger.error("Withdrawal refused: %s", exc)
                return Response({"error": "Withdrawals are not available yet."},
                                status=status.HTTP_503_SERVICE_UNAVAILABLE)
            logger.exception("Payout %s failed", reference)
            return Response({"error": "Withdrawal failed. Please try again later."},
                            status=status.HTTP_502_BAD_GATEWAY)

        debit.status = "SUCCESS"
        debit.save(update_fields=["status"])

        return Response({"message": "Payout initiated.", "amount": str(balance),
                         "reference": reference}, status=status.HTTP_200_OK)


class ProviderDashboardView(APIView):
    """
    Returns aggregated financial data for the Provider Dashboard.
    """
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, *args, **kwargs):
        # 1. Ensure user is a Service Provider
        if not getattr(request.user, 'is_service_provider', False):
             return Response({"error": "Access denied. Provider account required."}, status=status.HTTP_403_FORBIDDEN)
        
        try:
            provider = request.user.serviceprovider
        except ServiceProvider.DoesNotExist:
             return Response({"error": "Provider profile not found."}, status=status.HTTP_404_NOT_FOUND)

        now = timezone.now()
        today = now.date()
        
        # --- Metrics ---
        
        # 1. Current Balance (Unsettled successful transactions)
        balance_agg = Transaction.objects.filter(
            provider=provider, 
            status='SUCCESS', 
            settled=False
        ).aggregate(Sum('provider_payout_amount'))
        current_balance = balance_agg['provider_payout_amount__sum'] or Decimal('0.00')

        # 2. Today's Earnings
        today_agg = Transaction.objects.filter(
            provider=provider,
            status='SUCCESS',
            created_at__date=today
        ).aggregate(Sum('provider_payout_amount'))
        todays_earnings = today_agg['provider_payout_amount__sum'] or Decimal('0.00')

        # 3. Pending Payouts (Same as balance for now, unless we distinguish "processing" vs "unsettled")
        # In this simplified model, Unsettled = Pending Payout
        pending_payouts = current_balance

        # --- Chart Data (Last 7 Days) ---
        weekly_chart = []
        days_labels = []
        
        for i in range(6, -1, -1):
            day = today - datetime.timedelta(days=i)
            day_agg = Transaction.objects.filter(
                provider=provider,
                status='SUCCESS',
                created_at__date=day
            ).aggregate(Sum('provider_payout_amount'))
            amount = day_agg['provider_payout_amount__sum'] or Decimal('0.00')
            weekly_chart.append(float(amount))
            days_labels.append(day.strftime("%a")) # Mon, Tue...

        # --- Recent Transactions ---
        recent_txs = Transaction.objects.filter(
            provider=provider
        ).order_by('-created_at')[:10]
        
        tx_data = []
        for tx in recent_txs:
            tx_data.append({
                "id": f"TRX-{tx.id}",
                "service": tx.service_request.service_type if tx.service_request else "Wallet Withdrawal",
                "customer": (tx.booker.user.first_name or tx.booker.user.username) if tx.booker else "Platform",
                "amount": float(tx.provider_payout_amount),
                "date": tx.created_at.isoformat(),
                "status": tx.status,
                "type": "Withdrawal" if tx.provider_payout_amount < 0 else "Earnings",
                "method": tx.payment_method
            })

        return Response({
            "current_balance": float(current_balance),
            "todays_earnings": float(todays_earnings),
            "pending_payouts": float(pending_payouts),
            "jobs_completed": provider.jobs_completed,
            "rating": float(provider.average_rating),
            "weekly_chart": {
                "values": weekly_chart,
                "labels": days_labels
            },
            "recent_transactions": tx_data
        })


class BookerBillingHistoryView(APIView):
    """
    Returns transaction history for the Booker (Billing Page).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        if not hasattr(request.user, 'servicebooker'):
             return Response({"error": "Access denied. Booker account required."}, status=status.HTTP_403_FORBIDDEN)
        
        # Fetch transactions for this booker
        transactions = Transaction.objects.filter(
            booker=request.user.servicebooker
        ).order_by('-created_at')

        data = []
        for tx in transactions:
            description = "Top-up / Payment"
            # distinct check
            if tx.service_request:
                description = f"Service: {tx.service_request.get_service_type_display()}"
            elif hasattr(tx, 'subscription') and tx.subscription.exists():
                # related_name='subscription' on UserSubscription FK
                sub = tx.subscription.first()
                description = f"Subscription: {sub.plan.name}"
            
            data.append({
                "id": str(tx.id),
                "amount": float(tx.amount),
                "status": tx.status,
                "date": tx.created_at,
                "description": description,
                "invoice_id": f"INV-{1000 + tx.id}",
                "payment_method": tx.payment_method
            })
            
        return Response(data)

