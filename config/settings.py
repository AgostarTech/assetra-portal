import os
from pathlib import Path
from decouple import config
import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

# --------------------------------------------------
# SECURITY
# --------------------------------------------------
SECRET_KEY = config("SECRET_KEY")
DEBUG = config("DEBUG", default=False, cast=bool)
IS_PROD = not DEBUG

ALLOWED_HOSTS = [
    host.strip()
    for host in config(
        "ALLOWED_HOSTS",
        default="127.0.0.1,localhost,.onrender.com,assetra.africa,www.assetra.africa",
    ).split(",")
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in config(
        "CSRF_TRUSTED_ORIGINS",
        default="https://assetra.africa,https://www.assetra.africa,https://*.onrender.com",
    ).split(",")
    if origin.strip()
]

# Render / reverse-proxy TLS detection
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = config("SECURE_SSL_REDIRECT", default=IS_PROD, cast=bool)
SECURE_HSTS_SECONDS = 31536000 if IS_PROD else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = IS_PROD
SECURE_HSTS_PRELOAD = IS_PROD
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
REFERRER_POLICY = "strict-origin-when-cross-origin"

# --------------------------------------------------
# APPLICATIONS
# --------------------------------------------------
INSTALLED_APPS = [
    "jazzmin",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",

    # Project applications
    "accounts",
    "assets",
    "portfolios",
    "documents",
    "dashboards",
    "support",
    "audit.apps.AuditConfig",
]

# --------------------------------------------------
# MIDDLEWARE
# --------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # WhiteNoise for production static files
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

# --------------------------------------------------
# TEMPLATES
# --------------------------------------------------
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

WSGI_APPLICATION = "config.wsgi.application"

# --------------------------------------------------
# DATABASE - SUPABASE POSTGRESQL (CLOUD)
# --------------------------------------------------
DATABASE_URL = config("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
DATABASES = {
    "default": dj_database_url.config(
        default=DATABASE_URL,
        conn_max_age=600,
        ssl_require=not DATABASE_URL.startswith("sqlite"),
    )
}

# --------------------------------------------------
# SESSION & COOKIE MANAGEMENT
# --------------------------------------------------
SESSION_ENGINE = "django.contrib.sessions.backends.db"

# 30-minute sliding inactivity timeout + 5-minute pre-expiry warning
SESSION_IDLE_TIMEOUT_SECONDS = config("SESSION_IDLE_TIMEOUT_SECONDS", default=1800, cast=int)
SESSION_WARNING_SECONDS = config("SESSION_WARNING_SECONDS", default=300, cast=int)
SESSION_COOKIE_AGE = SESSION_IDLE_TIMEOUT_SECONDS
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

SESSION_COOKIE_NAME = "__Host-sessionid" if IS_PROD else "sessionid"
SESSION_COOKIE_SECURE = IS_PROD
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_PATH = "/"

CSRF_COOKIE_NAME = "__Host-csrftoken" if IS_PROD else "csrftoken"
CSRF_COOKIE_SECURE = IS_PROD
CSRF_COOKIE_HTTPONLY = False  # Keep False if frontend JS reads CSRF token for AJAX/ping requests
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_PATH = "/"

COOKIE_CONSENT_NAME = "assetra_cookie_consent"
COOKIE_CONSENT_MAX_AGE = 60 * 60 * 24 * 90  # 90 days

# --------------------------------------------------
# CUSTOM USER MODEL & BACKENDS
# --------------------------------------------------
AUTH_USER_MODEL = "accounts.CustomUser"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
]

# --------------------------------------------------
# AUTHENTICATION AND REDIRECTS
# --------------------------------------------------
LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "dashboards:role_router"
LOGOUT_REDIRECT_URL = "/accounts/login/"

# --------------------------------------------------
# TIMEZONE AND DATETIME HANDLING
# --------------------------------------------------
USE_TZ = True
TIME_ZONE = "Africa/Dar_es_Salaam"

# --------------------------------------------------
# STATIC FILES
# --------------------------------------------------
STATIC_URL = "/static/"
STATICFILES_DIRS = [
    BASE_DIR / "static",
]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Robust WhiteNoise storage for production
STATICFILES_STORAGE = "whitenoise.storage.CompressedStaticFilesStorage"

# --------------------------------------------------
# MEDIA FILES
# --------------------------------------------------
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# --------------------------------------------------
# DEFAULT PRIMARY KEY
# --------------------------------------------------
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------
# JAZZMIN ADMIN THEME
# --------------------------------------------------
JAZZMIN_SETTINGS = {
    "site_title": "Asset Portal Admin",
    "site_header": "Asset Portal",
    "site_brand": "Enterprise Portfolio",
    "welcome_sign": "Welcome to the Secure Admin Hub",
    "copyright": "Asset Portal Enterprise",
    "show_ui_builder": True,
}

JAZZMIN_UI_TWEAKS = {
    "theme": "darkly",
    "navbar": "navbar-dark",
    "sidebar": "sidebar-dark-warning",
    "accent": "accent-warning",
}

# --------------------------------------------------
# EMAIL CONFIGURATION (SMTP WITH TIMEOUT)
# --------------------------------------------------
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = config("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="agola.tom360@gmail.com")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="budxqijmyzqaziaq")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="Assetra Africa <agola.tom360@gmail.com>")
EMAIL_TIMEOUT = 10  # Prevents worker lockups by timing out after 10 seconds if SMTP hangs

# --------------------------------------------------
# AFRICA'S TALKING SMS CONFIGURATION
# --------------------------------------------------
AT_USERNAME = config("AT_USERNAME", default="sandbox")
AT_API_KEY = config("AT_API_KEY", default="atsk_2d7c42af1c97dab732786631f714aa99a64e4961983cade49a510c61403165b19705448d")