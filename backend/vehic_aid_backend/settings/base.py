import os
from pathlib import Path

import environ  # Requires django-environ

# Initialize environment variables
env = environ.Env(
    # Set casting, default value
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["*"]),
    CSRF_TRUSTED_ORIGINS=(list, ["http://127.0.0.1", "http://localhost"]),
)

ALLOWED_HOSTS = env("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ----------------------------------------------------------------------
# CRITICAL FIX: Load environment variables from the .env.dev file
# This must happen before SECRET_KEY is accessed.
# ----------------------------------------------------------------------
DOT_ENV_FILE = BASE_DIR / ".env"

if os.path.exists(DOT_ENV_FILE):
    environ.Env.read_env(str(DOT_ENV_FILE))
else:
    # Optional: Log an error if the .env file is missing in development
    print("WARNING: .env file not found. Ensure it is configured.")

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env("SECRET_KEY")  # This will now successfully load from the .env file
GROQ_API_KEY = env("GROQ_API_KEY", default=None)

# Core Applications
INSTALLED_APPS = [
    # Django Defaults
    "jazzmin",  # Professional Admin UI
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-Party Apps
    "rest_framework",  # Django REST Framework
    "rest_framework_simplejwt",  # JWT Authentication
    "rest_framework_simplejwt.token_blacklist",
    "channels",  # Real-time WebSockets
    "django_filters",  # Advanced filtering for DRF
    "django_cleanup.apps.CleanupConfig",  # Cleans old files on model delete
    "django_celery_results",  # New: To store and view task results
    "django_celery_beat",  # New: To manage and schedule periodic tasks (Beat)
    # "django_extensions",
    "corsheaders",  # CORS headers for web apps
    "drf_spectacular", # Swagger API Documentation
    "parler", # Django Parler (Multi-language)
    # "csp", # Content Security Policy
    "auditlog",  # Audit trail for money, verification and territory actions
    # Custom Vehic-Aid Apps
    "apps.users",
    "apps.services",
    "apps.payments",
    "apps.iot_devices",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # Serve static files directly
    "corsheaders.middleware.CorsMiddleware",  # CORS - must be before CommonMiddleware
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # Added for Multi-language support
    "django.middleware.common.CommonMiddleware",
    # "debug_toolbar.middleware.DebugToolbarMiddleware",  # Added for debugging
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "vehic_aid_backend.middleware.plan_access.PlanAccessMiddleware",
    "auditlog.middleware.AuditlogMiddleware",
    # "csp.middleware.CSPMiddleware", # Added CSP Middleware
]

ROOT_URLCONF = "vehic_aid_backend.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            BASE_DIR / "web_admin" / "templates",
            BASE_DIR / "vehic_aid_backend" / "templates", # Root templates
        ],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "vehic_aid_backend.wsgi.application"
ASGI_APPLICATION = "vehic_aid_backend.asgi.application"  # For Channels/WebSockets

# --- Authentication & Database ---
LOGIN_URL = "admin:login"
LOGIN_REDIRECT_URL = "/dashboard/"
LOGOUT_REDIRECT_URL = "/"

AUTH_USER_MODEL = "users.CustomUser"

# Use the env helper to read the database URL
# Use the env helper to read the database URL
DATABASES = {
    "default": env.db_url(
        "DATABASE_URL",
        # Explicitly requiring DATABASE_URL for Phase 1 production-ready state
    )
}
# --- Password Validation ---
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# --- Internationalization & Timezone (Indian Market) ---

# Multilingual Support - English, Hindi, and Regional Languages
LANGUAGE_CODE = "en"  # Default language
TIME_ZONE = "Asia/Kolkata"  # IST
USE_I18N = True
USE_L10N = True
USE_TZ = True

# Supported languages for Indian market
LANGUAGES = [
    ('en', 'English'),
    ('hi', 'हिन्दी (Hindi)'),
    ('bn', 'বাংলা (Bengali)'),
    ('te', 'తెలుగు (Telugu)'),
    ('mr', 'मराठी (Marathi)'),
    ('ta', 'தமிழ் (Tamil)'),
    ('gu', 'ગુજરાતી (Gujarati)'),
    ('kn', 'ಕನ್ನಡ (Kannada)'),
    ('ml', 'മലയാളം (Malayalam)'),
    ('pa', 'ਪੰਜਾਬੀ (Punjabi)'),
    ('or', 'ଓଡ଼ିଆ (Odia)'),
]
# Phase 2 candidates: Urdu (right-to-left UI work needed), Assamese, Maithili.

PARLER_LANGUAGES = {
    None: tuple({'code': code} for code, _name in LANGUAGES),
    'default': {'fallback': 'en', 'hide_untranslated': False},
}

# Path for translation files
LOCALE_PATHS = [
    BASE_DIR / 'locale',
]

# Middleware for language detection
# LocaleMiddleware is already listed in MIDDLEWARE above; do not insert it twice.


# --- Static and Media Files ---
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [
    BASE_DIR / "vehic_aid_backend" / "static",
]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "mediafiles"


# --- JWT Authentication Settings ---
from datetime import timedelta
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=7), # Task: Set to 7 days
    "REFRESH_TOKEN_LIFETIME": timedelta(days=14),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_TOKEN_CLASSES": ("rest_framework_simplejwt.tokens.AccessToken",),
}


# --- REST Framework Settings ---
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/day",
        "user": "1000/day",
        "booking": "20/hour",  # Custom scope for booking security
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "vehic_aid_backend.security.generic_exception_handler",
}

SPECTACULAR_SETTINGS = {
    'TITLE': 'Vehic-Aid Operational API',
    'DESCRIPTION': '''
    **Vehic-Aid Enterprise System API**
    
    This interface provides programmatic access to the Vehic-Aid breakdown assistance platform.
    Use this console to:
    *   Manage **Users** and Authentication
    *   Dispatch **Service Requests**
    *   Track **Vehicles** and IoT Telemetry
    *   Process **Payments** and Settlements
    
    *Note: All endpoints require JWT Authentication.*
    ''',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SWAGGER_UI_SETTINGS': {
        'deepLinking': True,
        'persistAuthorization': True,
        'displayOperationId': True,
    },
}

JAZZMIN_SETTINGS = {
    "site_title": "Vehic-Aid Admin",
    "site_header": "Vehic-Aid",
    "site_brand": "Vehic-Aid",
    "login_logo": "img/logo/vehic_aid_logo.png",
    "site_logo": "img/logo/vehic_aid_logo.png",
    "welcome_sign": "Welcome to Vehic-Aid Command Center",
    "copyright": "Vehic-Aid Technologies Ltd",
    "search_model": "users.CustomUser",
    "topmenu_links": [
        {"name": "Command Center",  "url": "admin:index", "permissions": ["auth.view_user"]},
        {"name": "Admin Panel", "url": "http://localhost:3000", "new_window": True},
        {"name": "Provider Portal", "url": "http://localhost:3001", "new_window": True},
        {"name": "Customer Portal", "url": "http://localhost:3003", "new_window": True},
        {"name": "API Console", "url": "swagger-ui", "new_window": True},
        {"name": "Return to Home", "url": "/", "new_window": False},
    ],
    "user_avatar": None, 
    "related_modal_active": True,
    "show_ui_builder": False,
    "custom_css": "css/jazzmin_fix.css",
}

JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": False,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "navbar-dark",
    "accent": "accent-primary",
    "navbar": "navbar-dark",
    "no_navbar_border": False,
    "navbar_fixed": False,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": True,
    "sidebar": "sidebar-dark-primary",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": False,
    "sidebar_nav_compact_style": False,
    "sidebar_drawer": True,
    "mobile_layout": "body-small",
}


# --- CORS Settings ---
CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

# --- Celery & Channels (Real-Time/Asynchronous) ---
# Message broker URL
CELERY_BROKER_URL = env("CELERY_BROKER_URL")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=CELERY_BROKER_URL)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

# Channels Layer configuration (using Redis locally/in prod)
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.pubsub.RedisChannelLayer",
        "CONFIG": {
            # Uses the ENV variable set in the .env.dev file
            "hosts": [env("CHANNEL_REDIS_URL", default="redis://localhost:6379/1")],
        },
    },
}

# --- Custom Constants ---
PLATFORM_COMMISSION_RATE = env("PLATFORM_COMMISSION_RATE", default="0.20")  # Decimal string; single source of truth for the commission
PLATFORM_FEE = 11.00  # ₹11 per service

# Payment Gateway (Razorpay/Stripe) Keys
RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID", default=None)
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET", default=None)

# --- Celery Beat Schedule ---
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    "check_subscription_expiry_daily": {
        "task": "apps.services.tasks.check_subscription_expiry",
        "schedule": crontab(hour=0, minute=0),  # Midnight every day
    },
    "auto_renew_subscriptions_daily": {
        "task": "apps.services.tasks.auto_renew_subscriptions",
        "schedule": crontab(hour=1, minute=0),  # 1 AM every day
    },
    "send_compliance_reminders_daily": {
        "task": "apps.services.tasks.send_compliance_reminders",
        "schedule": crontab(hour=9, minute=0),  # 9 AM every day
    },
    "escalate_stuck_requests_every_15_mins": {
        "task": "apps.services.tasks.auto_escalate_stuck_requests",
        "schedule": crontab(minute="*/15"),  # Every 15 minutes
    },
}

# Configures all models to use a BigAutoField (64-bit) for the primary key by default.
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Content Security Policy
CSP_DEFAULT_SRC = ("'self'",)
CSP_STYLE_SRC = ("'self'", "'unsafe-inline'", "fonts.googleapis.com")
CSP_SCRIPT_SRC = ("'self'", "'unsafe-inline'", "'unsafe-eval'", "maps.googleapis.com")
CSP_IMG_SRC = ("'self'", "data:", "maps.gstatic.com", "maps.googleapis.com")
CSP_FONT_SRC = ("'self'", "fonts.gstatic.com")

# --- Email Configuration (Gmail SMTP) ---
EMAIL_BACKEND = env('EMAIL_BACKEND', default='django.core.mail.backends.smtp.EmailBackend')
EMAIL_HOST = env('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = int(env('EMAIL_PORT', default=587))
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
EMAIL_USE_SSL = env.bool('EMAIL_USE_SSL', default=False)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='VehicAid <noreply@vehicaid.com>')
SERVER_EMAIL = env('SERVER_EMAIL', default=DEFAULT_FROM_EMAIL)
EMAIL_TIMEOUT = 10  # seconds

# SMS Configuration
SMS_PROVIDER = env('SMS_PROVIDER', default='fast2sms')
FAST2SMS_API_KEY = env('FAST2SMS_API_KEY', default='')
SMS_API_KEY = FAST2SMS_API_KEY # Alias for Service usage

# Google Maps Configuration
GOOGLE_MAPS_API_KEY = env("GOOGLE_MAPS_API_KEY", default="")

# Razorpay Webhook Configuration
RAZORPAY_WEBHOOK_SECRET = env("RAZORPAY_WEBHOOK_SECRET", default=None)  # never default to a guessable value
RAZORPAYX_ACCOUNT_NUMBER = env("RAZORPAYX_ACCOUNT_NUMBER", default=None)
IOT_INGEST_SECRET = env("IOT_INGEST_SECRET", default=None)  # HMAC key for device telemetry

# Firebase/Push Notification Configuration
FIREBASE_CONFIG = env.json("FIREBASE_CONFIG", default={})

# Import logging configuration
from .logging_config import LOGGING

# Add performance middleware
MIDDLEWARE.insert(1, 'vehic_aid_backend.middleware.performance.PerformanceMonitoringMiddleware')
MIDDLEWARE.insert(2, 'vehic_aid_backend.middleware.performance.DatabaseQueryCountMiddleware')

# Database connection pooling
DATABASES['default']['CONN_MAX_AGE'] = 600  # 10 minutes

# Cache configuration (using Redis)
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': env('REDIS_URL', default='redis://127.0.0.1:6379/1'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'vehicaid',
        'TIMEOUT': 300,  # 5 minutes default
    }
}

# Session using cache
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'
