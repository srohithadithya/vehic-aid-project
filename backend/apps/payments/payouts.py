"""
Bank-transfer boundary for provider withdrawals.

VehicAid must never record a withdrawal as paid unless money has actually been
sent. This module is the only place that talks to a payout provider. Until a
provider (for example RazorpayX or a bank API) is integrated and configured,
transfer() raises PayoutNotConfigured and the caller refuses the withdrawal.
"""
from django.conf import settings


class PayoutNotConfigured(Exception):
    """No payout provider is configured, so no transfer can be made."""


class PayoutGateway:
    def transfer(self, *, provider, amount, reference):
        if not getattr(settings, "RAZORPAYX_ACCOUNT_NUMBER", None):
            raise PayoutNotConfigured("Payout gateway is not configured.")
        # Integration point: create a contact/fund account for the provider's
        # bank details, then create a payout with `reference` as the idempotency
        # key. Raise on any failure so no ledger rows are written.
        raise PayoutNotConfigured("Payout gateway integration is not implemented yet.")
