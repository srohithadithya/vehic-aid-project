from decimal import Decimal

import pytest

from apps.payments import financial_tools
from apps.payments.financial_tools import (
    FinancialError,
    calculate_payout_splits,
    validate_payout_details,
)
from apps.users.models import CustomUser, ServiceProvider

RATE = financial_tools.PLATFORM_COMMISSION_RATE  # the configured rate, not a hard-coded one


def _expected(amount):
    commission = (Decimal(amount) * RATE).quantize(Decimal("0.01"))
    return commission, Decimal(amount) - commission


def test_payout_split_matches_configured_rate():
    splits = calculate_payout_splits(Decimal("1000.00"))
    commission, payout = _expected("1000.00")
    assert splits["platform_commission"] == commission
    assert splits["provider_payout_amount"] == payout


def test_payout_split_sums_to_total_for_rounding_case():
    amount = Decimal("123.45")
    splits = calculate_payout_splits(amount)
    assert splits["platform_commission"] + splits["provider_payout_amount"] == amount


def test_below_minimum_raises():
    with pytest.raises(FinancialError, match="below the minimum required amount"):
        calculate_payout_splits(Decimal("5.00"))


@pytest.mark.django_db
def test_ifsc_validation():
    user = CustomUser.objects.create_user(
        username="mock_sp", email="mock@sp.com", password="p", is_service_provider=True
    )
    provider = ServiceProvider.objects.create(
        user=user, bank_account_number="1234567890", bank_ifsc_code="HDFC0000123"
    )
    assert validate_payout_details(provider) is True

    provider.bank_ifsc_code = "HDFCB000123"
    with pytest.raises(FinancialError, match="Invalid IFSC code format"):
        validate_payout_details(provider)
