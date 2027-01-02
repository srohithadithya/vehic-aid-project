from django.contrib.auth.models import AbstractUser
from django.db import models
# gettext_lazy not used in this file

# --- Custom User Model ---


class CustomUser(AbstractUser):
    """
    Base user model using phone number/email for login.
    """
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('booker', 'Booker'),
        ('provider', 'Provider'),
    ]

    phone_number = models.CharField(max_length=15, unique=True, null=True, blank=True)
    fcm_device_token = models.TextField(null=True, blank=True, help_text="Firebase Cloud Messaging Token for Push Notifications")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='booker')

    # We will use 'username' only for the admin panel, primarily using phone for login
    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    # Custom roles based on user type (Legacy flags kept for compatibility)
    is_service_booker = models.BooleanField(
        default=True, help_text="Designates this user as a customer."
    )
    is_service_provider = models.BooleanField(
        default=False,
        help_text="Designates this user as a professional service provider.",
    )
    # Regional administration: a staff user with a managed state only sees and
    # manages that region (and city, when set). Superusers are never limited.
    managed_state = models.CharField(max_length=100, blank=True, default="",
                                     help_text="Staff only: limit this admin to one state.")
    managed_city = models.CharField(max_length=100, blank=True, default="",
                                    help_text="Staff only: further limit this admin to one city.")

    @property
    def is_regional_admin(self):
        return self.is_staff and not self.is_superuser and bool(self.managed_state)

    def save(self, *args, **kwargs):
        # Synchronize boolean flags with role field
        if self.is_superuser or self.is_staff:
            self.role = 'admin'
        elif self.is_service_provider:
            self.role = 'provider'
        elif self.is_service_booker:
            self.role = 'booker'
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email or self.username


# --- Profile Models (One-to-One with CustomUser) ---


class ServiceBooker(models.Model):
    """Profile data specific to the customer (Service Booker)."""

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, primary_key=True)
    preferred_language = models.CharField(max_length=5, default="en")
    # Allow storing a contact phone number on the profile to match test expectations
    phone_number = models.CharField(max_length=15, null=True, blank=True)
    # Linked to IoT device in iot_devices/models.py

    def __str__(self):
        return f"Booker: {self.user.username}"


class ServiceProvider(models.Model):
    """Profile data specific to the professional (Service Provider)."""

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, primary_key=True)

    # Verification Status (Crucial for compliance and quality)
    is_verified = models.BooleanField(
        default=False, help_text="True after admin verifies documents and background."
    )
    is_available = models.BooleanField(
        default=False, help_text="Provider toggle for receiving jobs."
    )

    # Banking/Payout Details (for automatic daily settlements)
    bank_account_number = models.CharField(max_length=20, blank=True, null=True)
    bank_ifsc_code = models.CharField(max_length=15, blank=True, null=True)

    # Operational Details
    service_types = models.JSONField(
        default=list,
        help_text="List of services provider is qualified for (e.g., 'Towing', 'Jumpstart').",
    )
    latitude = models.DecimalField(
        max_digits=10, decimal_places=8, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=10, decimal_places=8, null=True, blank=True
    )
    # Operating region, used for admin region filters.
    city = models.CharField(max_length=100, blank=True, default="", db_index=True)
    state = models.CharField(max_length=100, blank=True, default="", db_index=True)

    # Performance Metrics
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    jobs_completed = models.IntegerField(default=0)

    def __str__(self):
        return f"Provider: {self.user.username} ({'Verified' if self.is_verified else 'Unverified'})"


class Notification(models.Model):
    """Stores in-app notifications for users and admins."""
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read', 'created_at']),
        ]

    def __str__(self):
        return f"Notification for {self.user.username}: {self.title}"
