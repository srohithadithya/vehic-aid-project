"""
Region-based admin reporting and regional admin roles.

The key guarantee: a regional admin never sees or changes data outside the
state/city they manage, whatever query parameters they send.
"""
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.payments.models import Transaction
from apps.services.models import ServiceRequest, SubscriptionPlan, UserSubscription
from apps.services.regions import normalize_state, region_from_address
from apps.users.models import CustomUser, ServiceBooker, ServiceProvider


# --- address parsing ---------------------------------------------------------

@pytest.mark.parametrize("address,expected", [
    ("12 MG Road, Bengaluru, Karnataka 560001, India", ("Bengaluru", "Karnataka")),
    ("Andheri East, Mumbai, Maharashtra 400069, India", ("Mumbai", "Maharashtra")),
    ("Connaught Place, New Delhi, Delhi 110001, India", ("New Delhi", "Delhi")),
    ("Bhubaneswar, Orissa, India", ("Bhubaneswar", "Odisha")),
    ("19.076000, 72.877700", ("", "")),
    ("", ("", "")),
    (None, ("", "")),
])
def test_region_from_address(address, expected):
    assert region_from_address(address) == expected


def test_normalize_state():
    assert normalize_state("tamil nadu") == "Tamil Nadu"
    assert normalize_state("Pondicherry") == "Puducherry"
    assert normalize_state("Atlantis") == ""


# --- fixtures ----------------------------------------------------------------

@pytest.fixture(autouse=True)
def no_external_notifications():
    with patch("apps.services.signals.send_service_request_email"), \
         patch("apps.services.signals.sms_service"):
        yield


def _customer(name):
    user = CustomUser.objects.create_user(username=name, email=f"{name}@x.com", password="p")
    ServiceBooker.objects.create(user=user)
    return user


def _provider(name, city, state, verified=True):
    user = CustomUser.objects.create_user(
        username=name, email=f"{name}@x.com", password="p",
        is_service_provider=True, is_service_booker=False,
    )
    ServiceProvider.objects.create(user=user, is_verified=verified, is_available=True,
                                   city=city, state=state, latitude="12.9", longitude="77.5")
    return user


def _booking(booker, provider, address, status="COMPLETED", amount="500.00"):
    sr = ServiceRequest.objects.create(
        booker=booker, provider=provider, service_type="TOWING", status=status,
        latitude="12.97", longitude="77.59", location_name=address,
    )
    if amount:
        Transaction.objects.create(
            service_request=sr, booker=booker.servicebooker, provider=provider.serviceprovider,
            amount=Decimal(amount), provider_payout_amount=Decimal(amount) * Decimal("0.8"),
            status="SUCCESS", razorpay_order_id=f"order_{sr.pk}",
        )
    return sr


@pytest.fixture
def world(db):
    """Two regions with one customer, one provider and one paid booking each."""
    blr_cust, mum_cust = _customer("blr_cust"), _customer("mum_cust")
    blr_prov = _provider("blr_prov", "Bengaluru", "Karnataka")
    mum_prov = _provider("mum_prov", "Mumbai", "Maharashtra")
    _booking(blr_cust, blr_prov, "MG Road, Bengaluru, Karnataka 560001, India", amount="500.00")
    _booking(mum_cust, mum_prov, "Andheri, Mumbai, Maharashtra 400069, India", amount="900.00")
    return {"blr_cust": blr_cust, "mum_cust": mum_cust, "blr_prov": blr_prov, "mum_prov": mum_prov}


def _admin(username="boss", superuser=True, state="", city=""):
    return CustomUser.objects.create_user(
        username=username, email=f"{username}@x.com", password="p",
        is_staff=True, is_superuser=superuser, managed_state=state, managed_city=city,
    )


def _client(user):
    c = APIClient()
    c.force_authenticate(user=user)
    return c


# --- region fields -----------------------------------------------------------

def test_booking_region_is_filled_from_address(world):
    sr = ServiceRequest.objects.get(booker=world["blr_cust"])
    assert (sr.city, sr.state) == ("Bengaluru", "Karnataka")


# --- national admin filters ---------------------------------------------------

def test_dashboard_stats_filter_by_state(world):
    c = _client(_admin())
    all_data = c.get("/api/v1/services/admin/dashboard-stats/").json()
    ka = c.get("/api/v1/services/admin/dashboard-stats/?state=Karnataka").json()
    assert all_data["bookings"]["total"] == 2
    assert all_data["financials"]["total_revenue"] == 1400.0
    assert ka["bookings"]["total"] == 1
    assert ka["financials"]["total_revenue"] == 500.0
    assert ka["users"] == {"customers": 1, "providers": 1, "total": 2}


def test_dashboard_stats_filter_by_plan(world):
    plan = SubscriptionPlan.objects.create(name="PREMIUM", price=Decimal("199.00"))
    UserSubscription.objects.create(user=world["mum_cust"].servicebooker, plan=plan, is_active=True,
                                    end_date=timezone.now() + timedelta(days=30))
    data = _client(_admin()).get("/api/v1/services/admin/dashboard-stats/?plan=PREMIUM").json()
    assert data["bookings"]["total"] == 1
    assert data["financials"]["total_revenue"] == 900.0


def test_filters_list_regions_and_plans(world):
    data = _client(_admin()).get("/api/v1/services/admin/filters/").json()
    states = {r["state"]: r["cities"] for r in data["regions"]}
    assert states == {"Karnataka": ["Bengaluru"], "Maharashtra": ["Mumbai"]}
    assert data["locked"] is False


def test_leaderboard_ranks_and_scopes(world):
    c = _client(_admin())
    board = c.get("/api/v1/services/admin/leaderboard/").json()
    assert [x["username"] for x in board["top_customers"]] == ["mum_cust", "blr_cust"]
    assert board["top_customers"][0]["spend"] == 900.0
    ka = c.get("/api/v1/services/admin/leaderboard/?state=Karnataka").json()
    assert [x["username"] for x in ka["top_providers"]] == ["blr_prov"]
    assert ka["top_providers"][0]["jobs"] == 1
    assert ka["top_providers"][0]["earnings"] == 400.0


def test_user_detail_for_customer_and_provider(world):
    c = _client(_admin())
    cust = c.get(f"/api/v1/services/admin/users/{world['blr_cust'].pk}/").json()
    assert cust["role"] == "CUSTOMER"
    assert cust["state"] == "Karnataka"
    assert cust["stats"]["bookings"] == 1
    assert cust["stats"]["total_spend"] == 500.0
    prov = c.get(f"/api/v1/services/admin/users/{world['mum_prov'].pk}/").json()
    assert prov["role"] == "PROVIDER"
    assert prov["stats"]["jobs_completed"] == 1
    assert prov["stats"]["total_earnings"] == 720.0


def test_user_list_includes_region(world):
    rows = {u["username"]: u for u in _client(_admin()).get("/api/v1/services/admin/users/").json()}
    assert rows["blr_prov"]["state"] == "Karnataka"
    assert rows["mum_cust"]["city"] == "Mumbai"
    assert rows["boss"]["role"] == "ADMIN"


# --- regional admins -----------------------------------------------------------

def test_regional_admin_is_locked_to_their_state(world):
    c = _client(_admin("ka_admin", superuser=False, state="Karnataka"))
    # Asking for another state is ignored; the admin's own region wins.
    data = c.get("/api/v1/services/admin/dashboard-stats/?state=Maharashtra").json()
    assert data["bookings"]["total"] == 1
    assert data["financials"]["total_revenue"] == 500.0
    assert data["scope"]["locked"] is True

    users = {u["username"] for u in c.get("/api/v1/services/admin/users/").json()}
    assert users == {"blr_cust", "blr_prov"}

    bookings = c.get("/api/v1/services/admin/bookings/").json()
    assert {b["state"] for b in bookings} == {"Karnataka"}

    payments = c.get("/api/v1/services/admin/payments/").json()
    assert [p["amount"] for p in payments] == [500.0]

    filters = c.get("/api/v1/services/admin/filters/").json()
    assert [r["state"] for r in filters["regions"]] == ["Karnataka"]
    assert filters["locked"] is True


def test_regional_admin_cannot_open_users_outside_region(world):
    c = _client(_admin("ka_admin", superuser=False, state="Karnataka"))
    assert c.get(f"/api/v1/services/admin/users/{world['mum_cust'].pk}/").status_code == 404
    assert c.get(f"/api/v1/services/admin/users/{world['mum_prov'].pk}/").status_code == 404
    assert c.get(f"/api/v1/services/admin/users/{world['blr_prov'].pk}/").status_code == 200


def test_regional_admin_blocked_from_national_reports(world):
    c = _client(_admin("ka_admin", superuser=False, state="Karnataka"))
    assert c.get("/api/v1/iot/fleet-status/").status_code == 403
    assert c.get("/api/v1/services/subscriptions/analytics/").status_code == 403
    assert c.get("/api/v1/services/admin/ai-stats/").status_code == 403


def test_regional_admin_sees_only_in_region_activity_of_customer(world):
    # The Bengaluru customer also books in Mumbai; a Karnataka admin must not see that trip.
    _booking(world["blr_cust"], world["mum_prov"], "Bandra, Mumbai, Maharashtra 400050, India", amount="700.00")
    c = _client(_admin("ka_admin", superuser=False, state="Karnataka"))
    data = c.get(f"/api/v1/services/admin/users/{world['blr_cust'].pk}/").json()
    assert data["stats"]["bookings"] == 1
    assert data["stats"]["total_spend"] == 500.0
    assert {b["state"] for b in data["recent_bookings"]} == {"Karnataka"}
    assert [p["amount"] for p in data["recent_payments"]] == [500.0]


def test_non_admin_cannot_use_admin_endpoints(world):
    c = _client(world["blr_cust"])
    for url in ("/api/v1/services/admin/users/", "/api/v1/services/admin/providers/",
                "/api/v1/services/admin/leaderboard/", "/api/v1/services/admin/filters/"):
        assert c.get(url).status_code == 403


# --- provider administration -----------------------------------------------------

def test_admin_verifies_and_suspends_provider(world):
    c = _client(_admin())
    pk = world["blr_prov"].pk
    ServiceProvider.objects.filter(pk=pk).update(is_verified=False)
    assert c.get("/api/v1/services/admin/providers/?status=pending").json()[0]["id"] == pk

    resp = c.patch(f"/api/v1/services/admin/providers/{pk}/", {"is_verified": True}, format="json")
    assert resp.status_code == 200 and resp.json()["is_verified"] is True

    resp = c.patch(f"/api/v1/services/admin/providers/{pk}/", {"is_active": False}, format="json")
    assert resp.json()["is_active"] is False
    provider = ServiceProvider.objects.select_related("user").get(pk=pk)
    assert provider.user.is_active is False
    assert provider.is_available is False  # suspended providers get no jobs


def test_provider_region_update_validates_state(world):
    c = _client(_admin())
    pk = world["blr_prov"].pk
    assert c.patch(f"/api/v1/services/admin/providers/{pk}/", {"state": "Atlantis"},
                   format="json").status_code == 400
    resp = c.patch(f"/api/v1/services/admin/providers/{pk}/", {"state": "karnataka", "city": "Mysuru"},
                   format="json")
    assert resp.json()["state"] == "Karnataka" and resp.json()["city"] == "Mysuru"


def test_regional_admin_provider_limits(world):
    c = _client(_admin("ka_admin", superuser=False, state="Karnataka"))
    listed = [p["username"] for p in c.get("/api/v1/services/admin/providers/").json()]
    assert listed == ["blr_prov"]
    # Cannot touch a provider in another state...
    assert c.patch(f"/api/v1/services/admin/providers/{world['mum_prov'].pk}/",
                   {"is_verified": False}, format="json").status_code == 404
    # ...or move one of theirs out of the region.
    assert c.patch(f"/api/v1/services/admin/providers/{world['blr_prov'].pk}/",
                   {"state": "Maharashtra"}, format="json").status_code == 403


# --- admin team ---------------------------------------------------------------

def test_only_super_admins_manage_team(world):
    member = _admin("ops", superuser=False)
    regional = _client(_admin("ka_admin", superuser=False, state="Karnataka"))
    assert regional.get("/api/v1/services/admin/team/").status_code == 403
    assert regional.patch(f"/api/v1/services/admin/team/{member.pk}/",
                          {"managed_state": "Kerala"}, format="json").status_code == 403

    boss = _client(_admin())
    resp = boss.patch(f"/api/v1/services/admin/team/{member.pk}/",
                      {"managed_state": "kerala", "managed_city": "Kochi"}, format="json")
    assert resp.status_code == 200
    member.refresh_from_db()
    assert (member.managed_state, member.managed_city) == ("Kerala", "Kochi")
    assert member.is_regional_admin

    me = _client(member).get("/api/v1/services/admin/me/").json()
    assert me["is_regional_admin"] is True and me["managed_state"] == "Kerala"


def test_super_admin_region_cannot_be_set(world):
    boss = _client(_admin())
    other_super = _admin("boss2")
    assert boss.patch(f"/api/v1/services/admin/team/{other_super.pk}/",
                      {"managed_state": "Kerala"}, format="json").status_code == 400


def test_provider_sets_own_region_in_profile(world):
    c = _client(world["blr_prov"])
    assert c.patch("/api/v1/users/profile/", {"state": "Nowhere"}, format="json").status_code == 400
    data = c.patch("/api/v1/users/profile/", {"city": "Hubli", "state": "karnataka"}, format="json").json()
    assert data["user"]["city"] == "Hubli" and data["user"]["state"] == "Karnataka"
