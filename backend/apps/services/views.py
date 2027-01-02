from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from apps.users.models import ServiceBooker, ServiceProvider
from django.db.models import Avg, Count, Sum, Q

from django.db.models.functions import TruncMonth, ExtractHour
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
import logging

logger = logging.getLogger(__name__)

from .models import (
    ServiceRequest,
    Vehicle,
    SubscriptionPlan,
    UserSubscription,
    Review,
    VehicleExchange,
    HelplineCall,
    ServiceQuote,
    ChatMessage,
    SparePartStore,
    VehiclePlacement,
)
from .agent_logic import BookingAgent
from .dispatch_logic import trigger_dispatch
from .serializers import (
    ServiceRequestSerializer,
    SubscriptionPlanSerializer,
    UserSubscriptionSerializer,
    SubscriptionCreateSerializer,
    ChatMessageSerializer,
)




class AutoMindView(APIView):
    """
    AutoMind: Consolidated intelligence endpoint.
    Handles conversational triage and agentic booking.
    """
    permission_classes = [IsAuthenticated]
    throttle_scope = 'booking'

    def post(self, request, *args, **kwargs):
        agent = BookingAgent(request.user)
        # Expected data: latitude, longitude, service_type, description
        result = agent.process_booking(request.data)
        
        if result['status'] == 'SUCCESS':
            return Response(result, status=status.HTTP_201_CREATED)
        else:
            return Response(result, status=status.HTTP_202_ACCEPTED)

class ServiceRequestView(APIView):
    """Handles POST to create a new service request and GET to view status."""

    permission_classes = [IsAuthenticated]
    throttle_scope = 'booking'

    @extend_schema(request=ServiceRequestSerializer, responses={201: ServiceRequestSerializer})
    def post(self, request, *args, **kwargs):
        """Creates a new service request from the customer app."""
        serializer = ServiceRequestSerializer(data=request.data)

        if serializer.is_valid():
            # Ensure the vehicle belongs to the authenticated user
            vehicle = serializer.validated_data["vehicle"]
            if vehicle.owner != request.user:
                return Response(
                    {"error": "Vehicle does not belong to this user."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            # 1. Save request and link to user
            with transaction.atomic():
                service_request = serializer.save(
                    booker=request.user, priority="HIGH"
                )

                # 2. Trigger the automated dispatch process
                dispatch_result = trigger_dispatch(service_request)

            return Response(
                {
                    "id": service_request.id,
                    "status": dispatch_result["status"],
                    "message": "Service requested and dispatch initiated.",
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(responses={200: ServiceRequestSerializer(many=True)})
    def get(self, request, request_id=None, *args, **kwargs):
        """Retrieves the real-time status of an ongoing request OR lists recent requests."""
        # Ensure user is a booker
        if not hasattr(request.user, 'servicebooker'):
             return Response({"error": "User is not a registered service booker"}, status=status.HTTP_403_FORBIDDEN)

        booker = request.user.servicebooker

        if request_id:
            # Detail View
            service_request = get_object_or_404(
                ServiceRequest, id=request_id, booker=request.user
            )
            return Response(
                {
                    "id": service_request.id,
                    "service_type": service_request.service_type,
                    "status": service_request.status,
                    "provider_id": service_request.provider_id,
                    "created_at": service_request.created_at,
                    "provider_location": None,  # TODO: Fetch real-time from cache
                }
            )
        else:
            # List View (Dashboard)
            requests = ServiceRequest.objects.filter(booker=request.user).order_by('-created_at')[:20]
            # Use the existing serializer
            serializer = ServiceRequestSerializer(requests, many=True)
            return Response(serializer.data)


class ProviderStatusUpdateView(APIView):
    """Endpoint for the provider app to update job status (e.g., Arrived, Completed)."""

    permission_classes = [IsAuthenticated]  # Requires ServiceProvider Authentication

    def post(self, request, request_id, *args, **kwargs):
        provider = request.user.serviceprovider  # Assumes user is a ServiceProvider
        new_status = request.data.get("status")

        service_request = get_object_or_404(
            ServiceRequest, id=request_id, provider=request.user
        )

        if new_status not in dict(ServiceRequest.STATUS_CHOICES):
            return Response(
                {"error": "Invalid status value."}, status=status.HTTP_400_BAD_REQUEST
            )

        if new_status == "COMPLETED":
            # Completion requires payment confirmation which is handled by the payments app webhook
            return Response(
                {
                    "error": "Cannot set status to COMPLETED via API. Awaiting payment confirmation."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        service_request.status = new_status
        service_request.save()

        # Notify customer via Channels/Push Notification
        # send_status_update_to_customer(service_request)

        return Response(
            {
                "id": service_request.id,
                "status": new_status,
                "message": "Status updated successfully.",
            }
        )


class SubscriptionViewSet(viewsets.ViewSet):
    """CRUD-like endpoints for managing user subscriptions."""

    permission_classes = [IsAuthenticated]

    def list(self, request):
        """List all subscriptions for the authenticated user."""
        if not hasattr(request.user, 'servicebooker'):
            return Response([], status=status.HTTP_200_OK)
        subs = UserSubscription.objects.filter(user=request.user.servicebooker)
        serializer = UserSubscriptionSerializer(subs, many=True)
        return Response(serializer.data)

    def retrieve(self, request, pk=None):
        """Retrieve a specific subscription by ID."""
        sub = get_object_or_404(UserSubscription, pk=pk, user=request.user.servicebooker)
        serializer = UserSubscriptionSerializer(sub)
        return Response(serializer.data)

    def create(self, request):
        """Subscribe the user to a plan.
        Expected payload: {"plan": <plan_id>, "auto_renew": true/false}
        """
        serializer = SubscriptionCreateSerializer(data=request.data)
        if serializer.is_valid():
            # Attach the current user as the subscriber and set initial status
            validated = serializer.validated_data
            validated['user'] = request.user.servicebooker
            # API-created subscriptions should start as PENDING and inactive
            validated['status'] = 'PENDING'
            validated['is_active'] = False
            sub = UserSubscription.objects.create(**validated)
            out_serializer = UserSubscriptionSerializer(sub)
            return Response(out_serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        """Cancel an active subscription."""
        sub = get_object_or_404(UserSubscription, pk=pk, user=request.user.servicebooker)
        if sub.status != "ACTIVE":
            return Response({"error": "Only active subscriptions can be cancelled."}, status=status.HTTP_400_BAD_REQUEST)
        sub.cancel()
        return Response({"status": "CANCELLED", "message": "Subscription cancelled."})

    @action(detail=True, methods=["post"], url_path="renew")
    def renew(self, request, pk=None):
        """Renew an expired or cancelled subscription (if auto_renew is enabled)."""
        sub = get_object_or_404(UserSubscription, pk=pk, user=request.user.servicebooker)
        if not sub.auto_renew:
            return Response({"error": "Auto‑renew is not enabled for this subscription."}, status=status.HTTP_400_BAD_REQUEST)
        sub.renew()
        return Response({"status": sub.status, "message": "Subscription renewed."})

    @action(detail=False, methods=["get"], url_path="current")
    def current(self, request):
        """Return the currently active subscription, if any."""
        if not hasattr(request.user, 'servicebooker'):
            return Response({"detail": "User profile not found."}, status=status.HTTP_404_NOT_FOUND)
            
        sub = UserSubscription.objects.filter(user=request.user.servicebooker, is_active=True).first()
        if not sub:
            return Response({"detail": "No active subscription."}, status=status.HTTP_404_NOT_FOUND)
        serializer = UserSubscriptionSerializer(sub)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="plans", permission_classes=[AllowAny])
    def plans(self, request):
        """Return all available subscription plans."""
        plans = SubscriptionPlan.objects.all().order_by('price')
        # Filter for public display if needed, currently showing all
        serializer = SubscriptionPlanSerializer(plans, many=True)
        return Response(serializer.data)



class DashboardStatsView(APIView):
    """
    Aggregates high-level operational metrics for the Admin Dashboard.
    """
    permission_classes = [IsAuthenticated] # In prod, restrict to Admin only

    def get(self, request):
        # Admin Role Check (Task Requirement)
        if getattr(request.user, 'role', None) != 'admin':
             logger.warning(f"Unauthorized access to DashboardStats by {request.user}")
             return Response({"error": "Admin access required."}, status=status.HTTP_403_FORBIDDEN)
        
        from apps.services.admin_views import AdminScope

        scope = AdminScope(request)
        requests_qs = scope.requests()
        paid = scope.transactions().filter(status='SUCCESS')
        providers_qs = scope.providers()
        now = timezone.now()

        # 1. Booking Metrics
        total_requests = requests_qs.count()
        active_requests = requests_qs.filter(
            status__in=['PENDING_DISPATCH', 'DISPATCHED', 'ARRIVED', 'SERVICE_IN_PROGRESS',
                        'AWAITING_FINAL_FARE', 'FINAL_FARE_PENDING']
        ).count()
        completed_today = requests_qs.filter(status='COMPLETED', created_at__date=now.date()).count()

        # 2. Provider Metrics
        total_providers = providers_qs.count()
        online_providers = providers_qs.filter(is_available=True, user__is_active=True).count()
        pending_verification = providers_qs.filter(is_verified=False, user__is_active=True).count()

        # 3. Financial Metrics
        total_revenue = paid.aggregate(total=Sum('amount'))['total'] or 0

        # 4. Revenue Velocity (last 6 months)
        velocity_qs = paid.filter(created_at__gte=now - timedelta(days=180)).annotate(
            month=TruncMonth('created_at')).values('month').annotate(total=Sum('amount')).order_by('month')
        velocity_data = [{"name": v['month'].strftime('%b'), "total": float(v['total'])} for v in velocity_qs]

        # 5. Month-over-month growth (calendar months, year-aware)
        this_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        last_month = (this_month - timedelta(days=1)).replace(day=1)

        def growth(current, previous):
            return round(((current - previous) / previous) * 100, 1) if previous else 0

        def pct(value):
            return f"+{value}%" if value >= 0 else f"{value}%"

        current_m_rev = paid.filter(created_at__gte=this_month).aggregate(t=Sum('amount'))['t'] or 0
        last_m_rev = paid.filter(created_at__gte=last_month, created_at__lt=this_month).aggregate(t=Sum('amount'))['t'] or 0
        financial_growth = growth(float(current_m_rev), float(last_m_rev))
        booking_growth = growth(
            requests_qs.filter(created_at__gte=this_month).count(),
            requests_qs.filter(created_at__gte=last_month, created_at__lt=this_month).count(),
        )
        new_providers_this_month = providers_qs.filter(user__date_joined__gte=this_month).count()

        # 6. Users in scope
        customers = scope.customer_ids().count()

        # 7. Recent Activity
        recent_activity_data = [
            {
                "id": r.id,
                "type": r.service_type,
                "description": f"New {r.get_service_type_display()} request",
                "customer": r.booker.username if r.booker else "Unknown",
                "status": r.status,
                "city": r.city,
                "state": r.state,
                "created_at": r.created_at,
            }
            for r in requests_qs.select_related('booker').order_by('-created_at')[:5]
        ]

        return Response({
            "bookings": {
                "total": total_requests,
                "active": active_requests,
                "completed_today": completed_today,
                "growth": pct(booking_growth)
            },
            "providers": {
                "total": total_providers,
                "online": online_providers,
                "pending_verification": pending_verification,
                "growth": f"+{new_providers_this_month}"
            },
            "users": {
                "customers": customers,
                "providers": total_providers,
                "total": customers + total_providers,
            },
            "financials": {
                "total_revenue": float(total_revenue),
                "growth": pct(financial_growth),
                "velocity_data": velocity_data
            },
            "scope": {"state": scope.state, "city": scope.city, "plan": scope.plan, "locked": scope.locked},
            "recent_activity": recent_activity_data
        })

class SubscriptionAnalyticsView(APIView):
    """
    Automated reporting for subscription health and revenue.
    """
    permission_classes = [IsAuthenticated] # Should be Admin, but for test IsAuthenticated

    def get(self, request, *args, **kwargs):
        # Admin Role Check (Task Requirement)
        if getattr(request.user, 'role', None) != 'admin':
             logger.warning(f"Unauthorized access to SubscriptionAnalytics by {request.user}")
             return Response({"error": "Admin access required."}, status=status.HTTP_403_FORBIDDEN)
        if getattr(request.user, "is_regional_admin", False):
            # Not broken down by region yet, so regional admins must not see national data.
            return Response({"error": "Available to national admins only."}, status=status.HTTP_403_FORBIDDEN)
             
        # 1. Basic Counts
        total_active = UserSubscription.objects.filter(is_active=True).count()
        expiring_soon = UserSubscription.objects.filter(
            is_active=True, 
            end_date__lte=timezone.now() + timedelta(days=7)
        ).count()
        
        # 2. Plan Popularity
        plan_stats = SubscriptionPlan.objects.annotate(
            active_users=Count('subscriptions', filter=Q(subscriptions__is_active=True))
        ).values('name', 'active_users')
        
        # 3. Simulated Revenue (Sum of prices of all active subscriptions)
        total_mrr = UserSubscription.objects.filter(is_active=True).aggregate(
            mrr=Sum('plan__price')
        )['mrr'] or 0
        
        return Response({
            "total_active_subscriptions": total_active,
            "expiring_within_7_days": expiring_soon,
            "monthly_recurring_revenue": total_mrr,
            "plan_breakdown": list(plan_stats),
            "timestamp": timezone.now()
        })


class ReviewViewSet(viewsets.ModelViewSet):
    """CRUD endpoints for service reviews."""
    permission_classes = [IsAuthenticated]
    queryset = Review.objects.all()
    
    def get_serializer_class(self):
        from .serializers import ReviewSerializer
        return ReviewSerializer
    
    def get_queryset(self):
        """Filter reviews based on user role."""
        user = self.request.user
        if hasattr(user, 'servicebooker'):
            # Bookers see their own reviews
            return Review.objects.filter(booker=user.servicebooker)
        elif hasattr(user, 'serviceprovider'):
            # Providers see reviews about them
            return Review.objects.filter(provider=user.serviceprovider)
        return Review.objects.none()
    
    def create(self, request):
        """Create a review for a completed service."""
        from .serializers import ReviewSerializer
        serializer = ReviewSerializer(data=request.data)
        if serializer.is_valid():
            # Ensure the request belongs to the user
            service_request = serializer.validated_data['request']
            if service_request.booker != request.user:
                return Response(
                    {"error": "You can only review your own service requests."},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Check if request is completed
            if service_request.status != 'COMPLETED':
                return Response(
                    {"error": "Can only review completed services."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            review = serializer.save(
                booker=request.user.servicebooker,
                provider=service_request.provider.serviceprovider
            )
            
            # Update provider's average rating
            provider = service_request.provider.serviceprovider
            avg_rating = Review.objects.filter(provider=provider).aggregate(
                Avg('rating')
            )['rating__avg']
            provider.average_rating = round(avg_rating, 2)
            provider.save()
            
            return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class VehicleExchangeViewSet(viewsets.ModelViewSet):
    """CRUD endpoints for vehicle exchange requests."""
    permission_classes = [IsAuthenticated]
    queryset = VehicleExchange.objects.all()
    
    def get_serializer_class(self):
        from .serializers import VehicleExchangeSerializer
        return VehicleExchangeSerializer
    
    def get_queryset(self):
        """Filter exchanges for current user."""
        user = self.request.user
        if hasattr(user, 'servicebooker'):
            return VehicleExchange.objects.filter(
                request__booker=user
            )
        return VehicleExchange.objects.all()

    def perform_create(self, serializer):
        """
        Validate eligibility before creating an exchange request.
        User must have a subscription plan that supports 'is_exchange_eligible'.
        """
        user = self.request.user.servicebooker
        # Check for active subscription with exchange eligibility
        active_sub = UserSubscription.objects.filter(
            user=user, 
            is_active=True, 
            plan__is_exchange_eligible=True
        ).first()

        if not active_sub:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Your current subscription does not support Vehicle Exchange.")
            
        serializer.save()
    
    @action(detail=True, methods=['post'], url_path='provide')
    def provide_rental(self, request, pk=None):
        """Provider marks that the rental vehicle has been handed over."""
        exchange = self.get_object()
        # Verify user is a provider or admin (simple check)
        if hasattr(request.user, 'servicebooker'):
             return Response({"error": "Only providers can perform this action."}, status=status.HTTP_403_FORBIDDEN)
        
        exchange.status = 'PROVIDED'
        exchange.save()
        return Response({"status": "Rental vehicle provided.", "exchange_status": exchange.status})

    @action(detail=True, methods=['post'], url_path='complete')
    def complete_exchange(self, request, pk=None):
        """Mark exchange as completed (Rental returned, Original retrieved)."""
        exchange = self.get_object()
        exchange.status = 'COMPLETED'
        exchange.save()
        return Response({"status": "Exchange completed successfully."})


class ServiceQuoteViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only viewset for quotes (Quotes are generated by the system, not users).
    Users can Accept or Reject them.
    """
    permission_classes = [IsAuthenticated]
    queryset = ServiceQuote.objects.all()
    
    def get_serializer_class(self):
        from .serializers import ServiceQuoteSerializer
        return ServiceQuoteSerializer
    
    def get_queryset(self):
         user = self.request.user
         if hasattr(user, 'servicebooker'):
             return ServiceQuote.objects.filter(request__booker=user)
         if hasattr(user, 'serviceprovider'):
             return ServiceQuote.objects.filter(request__provider=user)
         return ServiceQuote.objects.none()

    @action(detail=True, methods=['post'], url_path='finalize')
    def finalize_fare(self, request, pk=None):
        """Allows provider to finalize the fare with spare parts."""
        quote = self.get_object()
        
        # Security: Only the assigned provider can finalize
        if request.user != quote.request.provider:
            return Response({"error": "Only the assigned provider can finalize the fare."}, status=status.HTTP_403_FORBIDDEN)
            
        spare_parts = request.data.get('spare_parts', []) # list of {'name': '...', 'price': 100}
        platform_fee = Decimal(str(request.data.get('platform_fee', 25.00)))
        
        try:
            quote.finalize_quote(spare_parts=spare_parts, platform_fee=platform_fee)
            return Response({
                "status": "Quote finalized.",
                "total": quote.dynamic_total,
                "breakup": {
                    "provider_payout": quote.provider_payout,
                    "platform_profit": quote.platform_profit,
                    "expenses": quote.expenses_amount
                }
            })
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], url_path='accept')
    def accept_quote(self, request, pk=None):
        quote = self.get_object()
        # Only the customer may accept; the provider can also see this quote.
        if quote.request.booker_id != request.user.id:
            return Response({"error": "Only the customer can accept this quote."}, status=status.HTTP_403_FORBIDDEN)
        if quote.status != 'PENDING':
             return Response({"error": "Quote is already processed."}, status=status.HTTP_400_BAD_REQUEST)
        
        quote.status = 'ACCEPTED'
        quote.save()
        
        # A final fare is not the end of the job: the request becomes COMPLETED, and
        # rewards are awarded, only when the payment is verified (apps/payments/views.py).
        return Response({"status": "Quote accepted.", "dynamic_total": quote.dynamic_total})

    @action(detail=True, methods=['post'], url_path='reject')
    def reject_quote(self, request, pk=None):
        quote = self.get_object()
        if quote.status != 'PENDING':
             return Response({"error": "Quote is already processed."}, status=status.HTTP_400_BAD_REQUEST)
        
        quote.status = 'REJECTED'
        quote.save()
        
        # Logic to cancel service request or request re-quote
        
        return Response({"status": "Quote rejected."})


class WalletViewSet(viewsets.ViewSet):
    """Wallet management endpoints."""
    permission_classes = [IsAuthenticated]
    from .models import Wallet
    queryset = Wallet.objects.all()
    
    def list(self, request):
        """Get current user's wallet balance and details."""
        from .models import Wallet
        from .serializers import WalletSerializer
        
        # Check if user has a booker profile
        if not hasattr(request.user, 'servicebooker'):
            return Response({"error": "Only service bookers have wallets."}, status=status.HTTP_403_FORBIDDEN)
            
        wallet, created = Wallet.objects.get_or_create(user=request.user.servicebooker)
        serializer = WalletSerializer(wallet)
        return Response(serializer.data)

    def retrieve(self, request, pk=None):
        pass

    @action(detail=False, methods=['post'], url_path='add-money')
    def add_money(self, request):
        """Add money to wallet."""
        from .models import Wallet
        from decimal import Decimal
        
        amount = Decimal(request.data.get('amount', 0))
        if amount <= 0:
            return Response(
                {"error": "Amount must be greater than 0"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        wallet, created = Wallet.objects.get_or_create(user=request.user.servicebooker)
        wallet.add_money(amount, f"Added ₹{amount} to wallet")
        
        return Response({
            "message": f"₹{amount} added successfully",
            "new_balance": wallet.balance
        })
    
    @action(detail=False, methods=['get'], url_path='transactions')
    def transactions(self, request):
        """Get wallet transaction history."""
        from .models import Wallet, WalletTransaction
        from .serializers import WalletTransactionSerializer
        
        wallet, created = Wallet.objects.get_or_create(user=request.user.servicebooker)
        transactions = WalletTransaction.objects.filter(wallet=wallet).order_by('-created_at')[:50]
        serializer = WalletTransactionSerializer(transactions, many=True)
        return Response(serializer.data)


class RewardsViewSet(viewsets.ViewSet):
    """Rewards program endpoints."""
    permission_classes = [IsAuthenticated]
    from .models import RewardsProgram
    queryset = RewardsProgram.objects.all()
    
    def list(self, request):
        """Get current user's rewards program details."""
        from .models import RewardsProgram
        from .serializers import RewardsProgramSerializer
        
        if not hasattr(request.user, 'servicebooker'):
            return Response({"error": "Only service bookers participate in rewards."}, status=status.HTTP_403_FORBIDDEN)

        rewards, created = RewardsProgram.objects.get_or_create(user=request.user.servicebooker)
        if created:
            rewards.generate_referral_code()
        
        serializer = RewardsProgramSerializer(rewards)
        return Response(serializer.data)

    def retrieve(self, request, pk=None):
        pass

    @action(detail=False, methods=['post'], url_path='redeem')
    def redeem_points(self, request):
        """Redeem reward points for wallet cash."""
        from .models import RewardsProgram
        
        points = int(request.data.get('points', 0))
        if points < 100:
            return Response(
                {"error": "Minimum 100 points required for redemption"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        rewards, created = RewardsProgram.objects.get_or_create(user=request.user.servicebooker)
        
        if rewards.redeem_points(points):
            cash_value = points * 0.10
            return Response({
                "message": f"{points} points redeemed for ₹{cash_value}",
                "remaining_points": rewards.points,
                "tier": rewards.tier
            })
        else:
            return Response(
                {"error": "Insufficient points"},
                status=status.HTTP_400_BAD_REQUEST
            )

    @action(detail=False, methods=['post'], url_path='submit-referral')
    def submit_referral(self, request):
        """Submit a referral code from another user."""
        from .models import RewardsProgram
        code = request.data.get('code')
        if not code:
            return Response({"error": "Referral code required"}, status=status.HTTP_400_BAD_REQUEST)
        
        referrer = RewardsProgram.objects.filter(referral_code=code).first()
        if not referrer:
            return Response({"error": "Invalid referral code"}, status=status.HTTP_400_BAD_REQUEST)
        
        if referrer.user == request.user.servicebooker:
            return Response({"error": "Cannot refer yourself"}, status=status.HTTP_400_BAD_REQUEST)
            
        # 1. Reward both parties
        referrer.add_points(500, f"Referral successful: {request.user.username}")
        referrer.referrals_made += 1
        referrer.save()
        
        me, created = RewardsProgram.objects.get_or_create(user=request.user.servicebooker)
        if not me.referral_code:
            me.generate_referral_code()
        me.add_points(200, "Referral bonus for joining")
        
        # 2. Track Referral relationship
        from .models import Referral
        Referral.objects.create(
            referrer=referrer.user,
            referred_user=request.user.servicebooker,
            reward_points=500
        )
        
        return Response({"message": "Referral successful! Points awarded to both."})

    @action(detail=False, methods=['get'], url_path='list-referrals')
    def list_referrals(self, request):
        """List users referred by the current user."""
        from .models import Referral
        referrals = Referral.objects.filter(referrer=request.user.servicebooker)
        data = [{
            "referred_user": r.referred_user.user.username,
            "reward_points": r.reward_points,
            "date": r.created_at
        } for r in referrals]
        return Response(data)
    
    @action(detail=False, methods=['get'], url_path='transactions')
    def transactions(self, request):
        """Get reward transaction history."""
        from .models import RewardsProgram, RewardTransaction
        from .serializers import RewardTransactionSerializer
        
        rewards, created = RewardsProgram.objects.get_or_create(user=request.user.servicebooker)
        transactions = RewardTransaction.objects.filter(
            rewards_program=rewards
        ).order_by('-created_at')[:50]
        serializer = RewardTransactionSerializer(transactions, many=True)
        return Response(serializer.data)


class HelplineCallViewSet(viewsets.ModelViewSet):
    """CRUD endpoints for helpline calls."""
    permission_classes = [IsAuthenticated]
    queryset = HelplineCall.objects.all()
    
    def get_serializer_class(self):
        from .serializers import HelplineCallSerializer
        return HelplineCallSerializer
    
    def get_queryset(self):
        """Filter calls for current user."""
        user = self.request.user
        if hasattr(user, 'servicebooker'):
            return HelplineCall.objects.filter(caller=user.servicebooker)
        elif hasattr(user, 'serviceprovider'):
            return HelplineCall.objects.filter(operator=user.serviceprovider)
        return HelplineCall.objects.all()



class VehicleViewSet(viewsets.ModelViewSet):
    "CRUD for user vehicles."
    permission_classes = [IsAuthenticated]
    queryset = Vehicle.objects.all()

    def get_serializer_class(self):
        from .serializers import VehicleSerializer
        return VehicleSerializer

    def get_queryset(self):
        "Users can only see their own vehicles."
        if hasattr(self.request.user, 'servicebooker'):
             return Vehicle.objects.filter(owner=self.request.user)
        return Vehicle.objects.none()


class ProviderJobView(viewsets.ViewSet):
    """
    Endpoints for providers to find and accept jobs.
    """
    permission_classes = [IsAuthenticated]

    def list(self, request):
        """List jobs currently assigned to the provider (for Mission Log/History)."""
        provider = getattr(request.user, 'serviceprovider', None)
        if not provider:
             return Response({"error": "User is not a service provider."}, status=status.HTTP_403_FORBIDDEN)
        
        jobs = ServiceRequest.objects.filter(provider=request.user).order_by('-created_at')
        from .serializers import ProviderJobSerializer
        serializer = ProviderJobSerializer(jobs, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def available(self, request):
        """List all open requests available for pickup (Dispatch Feed)."""
        jobs = ServiceRequest.objects.filter(status='PENDING_DISPATCH').order_by('-created_at')
        from .serializers import ProviderJobSerializer
        serializer = ProviderJobSerializer(jobs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def accept(self, request, pk=None):
        """Provider accepts a job."""
        job = get_object_or_404(ServiceRequest, pk=pk)
        
        if job.status != 'PENDING_DISPATCH':
             return Response({"error": "Job is no longer available."}, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if provider is available
        provider = getattr(request.user, 'serviceprovider', None)
        if not provider:
             return Response({"error": "User is not a service provider."}, status=status.HTTP_403_FORBIDDEN)

        job.provider = request.user
        job.status = 'DISPATCHED'
        job.save()
        
        return Response({"status": "Job accepted", "job_id": job.id})

    def retrieve(self, request, pk=None):
        """Retrieve details of a specific job assigned to or available to the provider."""
        job = get_object_or_404(ServiceRequest, pk=pk)
        from .serializers import ProviderJobSerializer
        serializer = ProviderJobSerializer(job)
        return Response(serializer.data)


class AIStatsView(APIView):
    """
    Endpoint for AI Monitor analytics.
    Aggregates conversational triage stats and machine learning health.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if getattr(request.user, 'role', None) != 'admin':
             logger.warning(f"Unauthorized access to AIStats by {request.user}")
             return Response({"error": "Admin access required."}, status=status.HTTP_403_FORBIDDEN)
        if getattr(request.user, "is_regional_admin", False):
            # Not broken down by region yet, so regional admins must not see national data.
            return Response({"error": "Available to national admins only."}, status=status.HTTP_403_FORBIDDEN)
        
        # 1. Triage Accuracy (Derived from successful sessions vs total)
        total_requests = ServiceRequest.objects.count()
        if total_requests == 0:
            return Response({
                "total_sessions": 0,
                "auto_booking_rate": 0,
                "triage_accuracy": 98.5,
                "core_engagement_growth": "+0%",
                "triage_data": [],
                "load_data": []
            })

        # Proxy for accuracy: (Total - Cancelled) / Total
        cancelled = ServiceRequest.objects.filter(status='CANCELLED').count()
        accuracy = round(((total_requests - cancelled) / total_requests) * 100, 1)
        
        # 2. Auto-booking rate: Source is APP or IOT
        auto_booked = ServiceRequest.objects.filter(source__in=['APP', 'IOT']).count()
        auto_rate = round((auto_booked / total_requests) * 100, 1)

        # 3. Interaction Flux (Last 24 Hours)
        last_24h = timezone.now() - timedelta(hours=24)
        
        load_qs = ServiceRequest.objects.filter(
            created_at__gte=last_24h
        ).annotate(hour=ExtractHour('created_at')).values('hour').annotate(count=Count('id')).order_by('hour')
        
        load_data = []
        for i in range(24):
            hour_str = f"{i:02d}:00"
            count = 0
            for item in load_qs:
                if item['hour'] == i:
                    count = item['count']
                    break
            load_data.append({"time": hour_str, "requests": count})

        # 4. Category Classification
        cat_qs = ServiceRequest.objects.values('service_type').annotate(count=Count('id')).order_by('-count')
        triage_data = []
        for cat in cat_qs:
            # Succesful requests for this type
            type_total = cat['count']
            type_cancelled = ServiceRequest.objects.filter(service_type=cat['service_type'], status='CANCELLED').count()
            type_acc = round(((type_total - type_cancelled) / type_total) * 100, 1) if type_total > 0 else 95.0
            
            triage_data.append({
                "name": cat['service_type'].replace('_', ' ').title(),
                "count": type_total,
                "accuracy": type_acc
            })

        # 5. Core Engagement Growth (Simulate based on weekly volume change)
        last_week = timezone.now() - timedelta(days=7)
        prev_week = timezone.now() - timedelta(days=14)
        
        this_week_count = ServiceRequest.objects.filter(created_at__gte=last_week).count()
        prev_week_count = ServiceRequest.objects.filter(created_at__range=[prev_week, last_week]).count()
        
        growth = 0
        if prev_week_count > 0:
            growth = round(((this_week_count - prev_week_count) / prev_week_count) * 100, 1)
        
        return Response({
            "total_sessions": total_requests * 5, # Multiplier to simulate browsing sessions
            "auto_booking_rate": auto_rate,
            "triage_accuracy": accuracy,
            "core_engagement_growth": f"{'+' if growth >= 0 else ''}{growth}%",
            "triage_data": triage_data[:4],
            "load_data": load_data[-12:], # Last 12 hours for visibility
        })


class ChatMessageViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    queryset = ChatMessage.objects.all()
    serializer_class = ChatMessageSerializer

    def get_queryset(self):
        request_id = self.request.query_params.get('request_id')
        if not request_id:
            return ChatMessage.objects.none()
            
        # Security: Only allow booker or provider of the request to see messages
        service_request = get_object_or_404(ServiceRequest, id=request_id)
        if self.request.user != service_request.booker and self.request.user != service_request.provider:
            return ChatMessage.objects.none()
            
        return ChatMessage.objects.filter(request=service_request).order_by('created_at')

    def perform_create(self, serializer):
        request_id = self.request.data.get('request')
        service_request = get_object_or_404(ServiceRequest, id=request_id)
        
        # Security: Only allow booker or provider to send messages
        if self.request.user != service_request.booker and self.request.user != service_request.provider:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("You are not part of this service request.")
            
        serializer.save(sender=self.request.user)


class ProviderLocationUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        provider = getattr(request.user, 'serviceprovider', None)
        if not provider:
            return Response({"error": "User is not a service provider."}, status=status.HTTP_403_FORBIDDEN)
        
        latitude = request.data.get("latitude")
        longitude = request.data.get("longitude")
        
        if latitude is None or longitude is None:
            return Response({"error": "Latitude and longitude are required."}, status=status.HTTP_400_BAD_REQUEST)
        
        provider.latitude = latitude
        provider.longitude = longitude
        provider.save()
        
        return Response({"status": "Location updated successfully."})


class VehiclePlacementViewSet(viewsets.ModelViewSet):
    """Endpoints for vehicle placement requests (moving vehicle after service)."""
    permission_classes = [IsAuthenticated]
    from .models import VehiclePlacement
    queryset = VehiclePlacement.objects.all()
    
    def get_serializer_class(self):
        from .serializers import VehiclePlacementSerializer
        return VehiclePlacementSerializer
        
    def get_queryset(self):
        user = self.request.user
        if hasattr(user, 'servicebooker'):
            return VehiclePlacement.objects.filter(request__booker=user)
        return VehiclePlacement.objects.all()
        
    def perform_create(self, serializer):
        serializer.save()

def haversine(lat1, lon1, lat2, lon2):
    import math
    # Radius of the Earth in km
    R = 6371.0
    
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    distance = R * c
    return distance

class SparePartStoreViewSet(viewsets.ReadOnlyModelViewSet):
    """Endpoints for providers to fetch nearby spare part stores."""
    permission_classes = [IsAuthenticated]
    queryset = SparePartStore.objects.all()
    
    def get_serializer_class(self):
        from .serializers import SparePartStoreSerializer
        return SparePartStoreSerializer

    @action(detail=False, methods=['get'], url_path='nearby')
    def nearby_stores(self, request):
        lat = request.query_params.get('lat')
        lng = request.query_params.get('lng')
        
        try:
            lat = float(lat)
            lng = float(lng)
        except (TypeError, ValueError):
            return Response({"error": "Invalid coordinates."}, status=status.HTTP_400_BAD_REQUEST)
            
        stores = SparePartStore.objects.all()
        nearby = []
        
        for store in stores:
            dist = haversine(lat, lng, float(store.latitude), float(store.longitude))
            if dist <= 20: # 20km radius
                data = self.get_serializer(store).data
                data['distance_km'] = round(dist, 2)
                nearby.append(data)
                
        # Sort by distance
        nearby.sort(key=lambda x: x['distance_km'])
        return Response(nearby)

