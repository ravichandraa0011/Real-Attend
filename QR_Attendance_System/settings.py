"""
Django settings for the Sharnbasva University Smart QR Attendance Platform.
"""

import os
import socket
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def detect_local_ip() -> str:
    """Return the primary LAN IPv4 address, falling back cleanly when offline."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(0.5)
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


# Institution branding
INSTITUTION_NAME = "Sharnbasva University"
INSTITUTION_SHORT = "SU"
INSTITUTION_LOCATION = "Kalaburagi, Karnataka"
INSTITUTION_PORTAL_TITLE = "Smart QR Attendance Platform"
ATTENDANCE_MIN_THRESHOLD = 75

# Security & runtime configuration
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "su-attendance-dev-key-change-in-production-9f8a7c6b5d4e3f2a1b0c",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("1", "true", "yes")

LOCAL_IP = detect_local_ip()
SERVER_PORT = int(os.environ.get("PORT", "8080"))

_extra_hosts = [
    h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()
]
ALLOWED_HOSTS = list(dict.fromkeys(["127.0.0.1", "localhost", LOCAL_IP, *_extra_hosts]))

_csrf_origins = [
    o.strip() for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o.strip()
]
CSRF_TRUSTED_ORIGINS = list(
    dict.fromkeys(
        [
            f"http://127.0.0.1:{SERVER_PORT}",
            f"http://localhost:{SERVER_PORT}",
            f"http://{LOCAL_IP}:{SERVER_PORT}",
            *_csrf_origins,
        ]
    )
)

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "FacultyView.apps.FacultyviewConfig",
    "StudentView.apps.StudentviewConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "QR_Attendance_System.urls"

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
                "FacultyView.context_processors.institution_context",
            ],
        },
    },
]

WSGI_APPLICATION = "QR_Attendance_System.wsgi.application"

# Database
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
