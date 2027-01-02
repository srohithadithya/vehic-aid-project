from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import Count, OuterRef, Subquery, Sum
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

# Local app imports
from apps.services.models import Review, ServiceRequest, SubscriptionPlan, UserSubscription
from apps.payments.models import Payment  # Transaction model alias
from apps.users.models import ServiceProvider

User = get_user_model()


# --- Region / plan scoping shared by every admin report -------------------------

class AdminScope:
    """
    Filters taken from ?state=&city=&plan= and applied the same way everywhere.
    Bookings and revenue are scoped by the booking's location; providers by
    their operating region; `plan` keeps only customers on that active plan.
    """

    def __init__(self, request):
        params = request.query_params
        self.state = params.get("state", "").strip()
        self.city = params.get("city", "").strip()
        self.plan = params.get("plan", "").strip()
        user = request.user
        self.locked = bool(getattr(user, "is_regional_admin", False))
        if self.locked:
            # Regional admins cannot widen their view: their region overrides the query.
            self.state = user.managed_state
            self.city = user.managed_city or self.city

    def covers_region(self, state, city):
        """True if a record located at (state, city) is inside this scope."""
        if self.state and (state or "").lower() != self.state.lower():
            return False
        if self.city and (city or "").lower() != self.city.lower():
            return False
        return True

    def _plan_booker_ids(self):
        return UserSubscription.objects.filter(is_active=True, plan__name=self.plan).values("user_id")

    def requests(self, qs=None, prefix=""):
        """Scope a ServiceRequest queryset, or any queryset reaching it through `prefix`."""
        qs = ServiceRequest.objects.all() if qs is None else qs
        if self.state:
            qs = qs.filter(**{f"{prefix}state__iexact": self.state})
        if self.city:
            qs = qs.filter(**{f"{prefix}city__iexact": self.city})
        if self.plan:
            qs = qs.filter(**{f"{prefix}booker_id__in": self._plan_booker_ids()})
        return qs

    def transactions(self, qs=None):
        qs = Payment.objects.all() if qs is None else qs
        if self.state or self.city:
            qs = self.requests(qs.filter(service_request__isnull=False), prefix="service_request__")
        elif self.plan:
            qs = qs.filter(booker_id__in=self._plan_booker_ids())
        return qs

    def providers(self, qs=None):
        qs = ServiceProvider.objects.all() if qs is None else qs
        if self.state:
            qs = qs.filter(state__iexact=self.state)
        if self.city:
            qs = qs.filter(city__iexact=self.city)
        return qs

    def customer_ids(self):
        """Customers in scope: anyone who booked in the region (or all bookers when unscoped)."""
        if self.state or self.city:
            return self.requests().exclude(booker__isnull=True).values("booker_id").distinct()
        qs = User.objects.filter(is_service_booker=True)
        if self.plan:
            qs = qs.filter(pk__in=self._plan_booker_ids())
        return qs.values("pk")


def _money(value):
    return float(value or 0)


def _role(user):
    if user.is_staff or user.is_superuser:
        return 'ADMIN'
    return 'PROVIDER' if user.is_service_provider else 'CUSTOMER'


def _user_in_scope(scope, user):
    """Regional admins may only open providers based in, or customers who booked in, their region."""
    if not (scope.state or scope.city):
        return True
    role = _role(user)
    if role == 'PROVIDER':
        profile = ServiceProvider.objects.filter(user=user).first()
        return bool(profile) and scope.covers_region(profile.state, profile.city)
    if role == 'CUSTOMER':
        return scope.requests(ServiceRequest.objects.filter(booker=user)).exists()
    return not scope.locked  # other admins are hidden from regional admins


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_me(request):
    """Who is signed in to the admin app, and which region (if any) they are limited to."""
    u = request.user
    return Response({
        "id": u.pk,
        "username": u.username,
        "is_superuser": u.is_superuser,
        "is_regional_admin": u.is_regional_admin,
        "managed_state": u.managed_state,
        "managed_city": u.managed_city,
    })


@api_view(['GET'])
@permission_classes([IsAdminUser])
def admin_filters(request):
    """States with their cities (from bookings and providers) and plan names, for filter dropdowns."""
    pairs = set(
        ServiceRequest.objects.exclude(state="").values_list("state", "city").distinct()
    ) | set(
        ServiceProvider.objects.exclude(state="").values_list("state", "city").distinct()
    )
    scope = AdminScope(request)
    regions = {}
    if scope.locked:
        pairs = {(st, c) for st, c in pairs if scope.covers_region(st, c)} or {(scope.state, scope.city)}
    for state, city in pairs:
        cities = regions.setdefault(state, set())
        if city:
            cities.add(city)
    return Response({
        "regions": [{"state": st, "cities": sorted(c)} for st, c in sorted(regions.items())],
        "plans": list(SubscriptionPlan.objects.order_by("price").values_list("name", flat=True)),
        "locked": scope.locked,
    })


@api_view(['GET'])
@permission_classes([IsAdminUser])
def leaderboard(request):
    """Top customers by spend and top providers by completed jobs, within the current scope."""
    scope = AdminScope(request)
    try:
        limit = max(1, min(int(request.query_params.get("limit", 10)), 50))
    except ValueError:
        limit = 10

    paid = scope.transactions().filter(status="SUCCESS")
    customers = (
        paid.exclude(booker__isnull=True)
        .values("booker_id", "booker__user__username")
        .annotate(spend=Sum("amount"), bookings=Count("id"))
        .order_by("-spend")[:limit]
    )

    jobs = dict(
        scope.requests().filter(status="COMPLETED").exclude(provider__isnull=True)
        .values("provider_id").annotate(n=Count("id")).values_list("provider_id", "n")
    )
    earnings = dict(
        paid.filter(provider__isnull=False, provider_payout_amount__gt=0)
        .values("provider_id").annotate(total=Sum("provider_payout_amount"))
        .values_list("provider_id", "total")
    )
    ranked = sorted(set(jobs) | set(earnings),
                    key=lambda pid: (jobs.get(pid, 0), earnings.get(pid, 0)), reverse=True)[:limit]
    profiles = scope.providers(ServiceProvider.objects.select_related("user")).in_bulk(ranked) \
        if scope.locked else ServiceProvider.objects.select_related("user").in_bulk(ranked)

    return Response({
        "top_customers": [
            {"id": c["booker_id"], "username": c["booker__user__username"],
             "spend": _money(c["spend"]), "bookings": c["bookings"]}
            for c in customers
        ],
        "top_providers": [
            {"id": pid, "username": profiles[pid].user.username,
             "jobs": jobs.get(pid, 0), "earnings": _money(earnings.get(pid)),
             "rating": float(profiles[pid].average_rating),
             "city": profiles[pid].city, "state": profiles[pid].state}
            for pid in ranked if pid in profiles
        ],
    })


@api_view(['GET'])
@permission_classes([IsAdminUser])
def user_detail(request, pk):
    """Drill-down for one customer or provider: profile, region, activity and money."""
    user = get_object_or_404(User, pk=pk)
    scope = AdminScope(request)
    if not _user_in_scope(scope, user):
        return Response({"error": "User not found."}, status=404)  # same as missing: no probing
    role = _role(user)
    data = {
        "id": user.pk,
        "username": user.username,
        "full_name": f"{user.first_name} {user.last_name}".strip(),
        "email": user.email,
        "phone_number": user.phone_number,
        "role": role,
        "is_active": user.is_active,
        "date_joined": user.date_joined.isoformat(),
    }

    def booking_row(sr):
        return {"id": sr.id, "service_type": sr.service_type, "status": sr.status,
                "city": sr.city, "state": sr.state, "created_at": sr.created_at.isoformat()}

    if role == 'CUSTOMER':
        bookings = ServiceRequest.objects.filter(booker=user)
        payments = Payment.objects.filter(booker_id=user.pk)
        if scope.locked:
            # A customer who also booked elsewhere: show only this region's activity.
            bookings = scope.requests(bookings)
            payments = scope.transactions(payments)
        latest = bookings.order_by("-created_at").first()
        sub = (UserSubscription.objects.filter(user_id=user.pk, is_active=True)
               .select_related("plan").first())
        paid = payments.filter(status="SUCCESS")
        data.update({
            "city": latest.city if latest else "",
            "state": latest.state if latest else "",
            "plan": sub.plan.name if sub else "FREE",
            "vehicles": user.vehicles.count(),
            "stats": {
                "bookings": bookings.count(),
                "completed": bookings.filter(status="COMPLETED").count(),
                "cancelled": bookings.filter(status="CANCELLED").count(),
                "total_spend": _money(paid.aggregate(t=Sum("amount"))["t"]),
            },
            "recent_bookings": [booking_row(sr) for sr in bookings.order_by("-created_at")[:10]],
            "recent_payments": [
                {"id": p.id, "amount": _money(p.amount), "status": p.status,
                 "created_at": p.created_at.isoformat()}
                for p in payments.order_by("-created_at")[:10]
            ],
        })
    elif role == 'PROVIDER':
        profile = ServiceProvider.objects.filter(user=user).first()
        jobs = ServiceRequest.objects.filter(provider=user)
        ledger = Payment.objects.filter(provider_id=user.pk, status="SUCCESS")
        credits = ledger.filter(provider_payout_amount__gt=0)
        data.update({
            "city": profile.city if profile else "",
            "state": profile.state if profile else "",
            "is_verified": bool(profile and profile.is_verified),
            "is_available": bool(profile and profile.is_available),
            "service_types": profile.service_types if profile else [],
            "stats": {
                "jobs_completed": jobs.filter(status="COMPLETED").count(),
                "jobs_total": jobs.count(),
                "rating": float(profile.average_rating) if profile else 0.0,
                "reviews": Review.objects.filter(provider_id=user.pk).count(),
                "total_earnings": _money(credits.aggregate(t=Sum("provider_payout_amount"))["t"]),
                "unsettled_balance": _money(
                    credits.filter(settled=False).aggregate(t=Sum("provider_payout_amount"))["t"]),
                "total_withdrawn": _money(-(ledger.filter(provider_payout_amount__lt=0)
                                            .aggregate(t=Sum("provider_payout_amount"))["t"] or Decimal("0"))),
            },
            "recent_jobs": [booking_row(sr) for sr in jobs.order_by("-created_at")[:10]],
        })
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def user_list(request):
    """Return a list of all users with basic profile info."""
    latest = ServiceRequest.objects.filter(booker=OuterRef("pk")).order_by("-created_at")
    scope = AdminScope(request)
    users = User.objects.all()
    if scope.state or scope.city:
        users = users.filter(
            pk__in=scope.providers().values("user_id")
        ) | users.filter(pk__in=scope.customer_ids())
    users = (
        users.select_related("serviceprovider")
        .annotate(last_city=Subquery(latest.values("city")[:1]),
                  last_state=Subquery(latest.values("state")[:1]))
        .order_by('-date_joined')
    )
    data = []
    for u in users:
        role = _role(u)
        provider = getattr(u, "serviceprovider", None) if role == 'PROVIDER' else None
        data.append({
            'city': provider.city if provider else (u.last_city or ''),
            'state': provider.state if provider else (u.last_state or ''),
            'id': u.id,
            'username': u.username,
            'email': u.email,
            'role': role,
            'phone_number': u.phone_number,
            'is_active': u.is_active,
            'date_joined': u.date_joined.isoformat(),
        })
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def service_request_list(request):
    """Return a detailed list of all service requests."""
    qs = AdminScope(request).requests(
        ServiceRequest.objects.select_related('booker', 'provider', 'vehicle')
    ).order_by('-created_at')
    data = []
    for sr in qs:
        # Robust check for customer/provider name
        customer = 'Unknown'
        if sr.booker:
            if hasattr(sr.booker, 'username'):
                customer = sr.booker.username
            elif hasattr(sr.booker, 'user'):
                customer = sr.booker.user.username
        
        provider = 'Unassigned'
        if sr.provider:
            if hasattr(sr.provider, 'username'):
                provider = sr.provider.username
            elif hasattr(sr.provider, 'user'):
                provider = sr.provider.user.username

        data.append({
            'id': sr.id,
            'customer': customer,
            'provider': provider,
            'service_type': sr.service_type,
            'status': sr.status,
            'location': sr.location_name or f"{sr.latitude}, {sr.longitude}",
            'city': sr.city,
            'state': sr.state,
            'latitude': float(sr.latitude) if sr.latitude else 0.0,
            'longitude': float(sr.longitude) if sr.longitude else 0.0,
            'customer_notes': sr.customer_notes or '',
            'priority': sr.priority,
            'created_at': sr.created_at.isoformat(),
            'description': sr.customer_notes or '',
        })
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def payment_list(request):
    """Return a list of all payment transactions."""
    qs = AdminScope(request).transactions(
        Payment.objects.select_related('booker', 'provider', 'service_request')
    ).order_by('-created_at')
    data = []
    for p in qs:
        # Payment -> Booker (Profile) -> User -> Username
        user_name = 'Unknown'
        if p.booker:
            if hasattr(p.booker, 'user'):
                user_name = p.booker.user.username
            elif hasattr(p.booker, 'username'):
                user_name = p.booker.username

        data.append({
            'id': p.id,
            'user': user_name,
            'amount': float(p.amount),
            'status': p.status,
            'payment_method': p.payment_method or 'RAZORPAY',
            'transaction_id': f"TRX-{p.id}",
            'created_at': p.created_at.isoformat(),
            'service_request_id': p.service_request.id if p.service_request else None,
            'city': p.service_request.city if p.service_request else '',
            'state': p.service_request.state if p.service_request else '',
        })
    return Response(data)


# --- Provider administration -------------------------------------------------

def _truthy(value):
    """JSON booleans, or "true"/"false" strings from form posts."""
    return str(value).strip().lower() in ("true", "1", "yes")


def _provider_row(p, jobs_done=None):
    u = p.user
    return {
        "id": u.pk,
        "username": u.username,
        "full_name": f"{u.first_name} {u.last_name}".strip(),
        "email": u.email,
        "phone_number": u.phone_number,
        "city": p.city,
        "state": p.state,
        "is_verified": p.is_verified,
        "is_available": p.is_available,
        "is_active": u.is_active,
        "rating": float(p.average_rating),
        "jobs_completed": jobs_done if jobs_done is not None else p.jobs_completed,
        "service_types": p.service_types,
        "date_joined": u.date_joined.isoformat(),
    }


@api_view(['GET'])
@permission_classes([IsAdminUser])
def provider_list(request):
    """Providers in scope. ?status=pending|verified|suspended narrows the list."""
    qs = AdminScope(request).providers(ServiceProvider.objects.select_related("user"))
    status_filter = request.query_params.get("status", "")
    if status_filter == "pending":
        qs = qs.filter(is_verified=False, user__is_active=True)
    elif status_filter == "verified":
        qs = qs.filter(is_verified=True, user__is_active=True)
    elif status_filter == "suspended":
        qs = qs.filter(user__is_active=False)
    done = dict(
        ServiceRequest.objects.filter(status="COMPLETED", provider_id__in=qs.values("user_id"))
        .values("provider_id").annotate(n=Count("id")).values_list("provider_id", "n")
    )
    rows = [_provider_row(p, done.get(p.pk, 0)) for p in qs.order_by("is_verified", "-user__date_joined")]
    return Response(rows)


@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def provider_update(request, pk):
    """
    Verify/unverify, suspend/reactivate, or move a provider to another region.
    Changes are recorded by the audit log with the acting admin.
    """
    from apps.services.regions import normalize_state

    scope = AdminScope(request)
    provider = ServiceProvider.objects.select_related("user").filter(pk=pk).first()
    if provider is None or (scope.locked and not scope.covers_region(provider.state, provider.city)):
        return Response({"error": "Provider not found."}, status=404)

    data = request.data
    if "state" in data or "city" in data:
        raw_state = (data.get("state", provider.state) or "").strip()
        state = normalize_state(raw_state)
        if raw_state and not state:
            return Response({"error": "Unknown state."}, status=400)
        city = (data.get("city", provider.city) or "").strip()[:100]
        if scope.locked and not scope.covers_region(state, city):
            return Response({"error": "You can only assign providers within your region."}, status=403)
        provider.state, provider.city = state, city
    if "is_verified" in data:
        provider.is_verified = _truthy(data["is_verified"])
    provider.save()

    if "is_active" in data:
        active = _truthy(data["is_active"])
        provider.user.is_active = active
        provider.user.save(update_fields=["is_active"])
        if not active and provider.is_available:
            provider.is_available = False  # a suspended provider must not receive jobs
            provider.save(update_fields=["is_available"])
    return Response(_provider_row(provider))


# --- Admin team (super admins assign regions) -----------------------------------

def _require_superuser(request):
    if not request.user.is_superuser:
        return Response({"error": "Only super admins can manage the admin team."}, status=403)
    return None


def _team_row(u):
    return {
        "id": u.pk, "username": u.username, "email": u.email,
        "is_superuser": u.is_superuser, "is_active": u.is_active,
        "managed_state": u.managed_state, "managed_city": u.managed_city,
    }


@api_view(['GET'])
@permission_classes([IsAdminUser])
def team_list(request):
    denied = _require_superuser(request)
    if denied:
        return denied
    staff = User.objects.filter(is_staff=True).order_by("-is_superuser", "username")
    return Response([_team_row(u) for u in staff])


@api_view(['PATCH'])
@permission_classes([IsAdminUser])
def team_update(request, pk):
    """Assign (or clear) the region an admin manages. Empty state = national access."""
    from apps.services.regions import normalize_state

    denied = _require_superuser(request)
    if denied:
        return denied
    member = get_object_or_404(User, pk=pk, is_staff=True)
    if member.is_superuser:
        return Response({"error": "Super admins always have national access."}, status=400)
    raw_state = (request.data.get("managed_state") or "").strip()
    state = normalize_state(raw_state)
    if raw_state and not state:
        return Response({"error": "Unknown state."}, status=400)
    member.managed_state = state
    member.managed_city = (request.data.get("managed_city") or "").strip()[:100] if state else ""
    member.save(update_fields=["managed_state", "managed_city"])
    return Response(_team_row(member))
