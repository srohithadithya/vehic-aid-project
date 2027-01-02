from django.urls import path

from .views import (
    BookerBillingHistoryView,
    PaymentInitiationView,
    PaymentVerifyView,
    PayoutInitiationView,
    ProviderDashboardView,
    RazorpayWebhookView,
)

urlpatterns = [
    path("dashboard/provider/", ProviderDashboardView.as_view(), name="provider-dashboard"),
    path("history/booker/", BookerBillingHistoryView.as_view(), name="booker-billing-history"),
    path("create-order/", PaymentInitiationView.as_view(), name="create-order"),
    path("verify/", PaymentVerifyView.as_view(), name="payment-verify"),
    path("webhook/razorpay/", RazorpayWebhookView.as_view(), name="razorpay-webhook"),
    path("payout/initiate/", PayoutInitiationView.as_view(), name="payout-initiate"),
    # The former mock confirm endpoint (/confirm/) has been removed on purpose.
]
