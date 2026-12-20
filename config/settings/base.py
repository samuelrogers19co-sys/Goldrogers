from pathlib import Path
import os

import dj_database_url
import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="django-insecure-development-only-change-me")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = [host.strip() for host in env("ALLOWED_HOSTS", default="localhost,127.0.0.1").split(",") if host.strip()]

INSTALLED_APPS = [
    "unfold",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "storages",
    "django.contrib.sites",
    "django.contrib.sitemaps",
    "adminsortable2",
    "apps.cms.apps.CmsConfig",
    "apps.core.apps.CoreConfig",
    "apps.services.apps.ServicesConfig",
    "apps.shop.apps.ShopConfig",
    "apps.cart.apps.CartConfig",
    "apps.orders.apps.OrdersConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.cms.middleware.CSPNonceMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.cms.middleware.SiteMaintenanceMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.cms.context_processors.cms_context",
                "apps.shop.context_processors.shop_context",
                "apps.cart.context_processors.cart_context",
            ],
        },
    }
]

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Nairobi"
USE_I18N = True
USE_TZ = True
SITE_ID = 1

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
digital_file_storage = env("DIGITAL_FILE_STORAGE", default="local").strip().lower()
if digital_file_storage == "backblaze":
    b2_options = {
        "bucket_name": env("B2_BUCKET_NAME", default=""),
        "endpoint_url": env("B2_ENDPOINT_URL", default=""),
        "region_name": env("B2_REGION_NAME", default=""),
        "access_key": env("B2_APPLICATION_KEY_ID", default=""),
        "secret_key": env("B2_APPLICATION_KEY", default=""),
        "querystring_auth": True,
        "querystring_expire": 900,
        "file_overwrite": False,
        "default_acl": None,
    }
    missing_b2_settings = [
        name for name, value in (
            ("B2_BUCKET_NAME", b2_options["bucket_name"]),
            ("B2_ENDPOINT_URL", b2_options["endpoint_url"]),
            ("B2_REGION_NAME", b2_options["region_name"]),
            ("B2_APPLICATION_KEY_ID", b2_options["access_key"]),
            ("B2_APPLICATION_KEY", b2_options["secret_key"]),
        ) if not value
    ]
    if missing_b2_settings:
        raise ImproperlyConfigured(
            "DIGITAL_FILE_STORAGE=backblaze requires: " + ", ".join(missing_b2_settings)
        )
    STORAGES["digital_products"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": b2_options,
    }
elif digital_file_storage == "local":
    STORAGES["digital_products"] = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {
            "location": BASE_DIR / "private-downloads",
            "base_url": None,
        },
    }
else:
    raise ImproperlyConfigured(
        "DIGITAL_FILE_STORAGE must be either 'local' or 'backblaze'."
    )
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Gold Rogers <mtangerodger@gmail.com>")
OWNER_EMAIL = env("OWNER_EMAIL", default="mtangerodger@gmail.com")

WHATSAPP_NUMBER = env("WHATSAPP_NUMBER", default="254708207599")
ADMIN_URL = env("ADMIN_URL", default="admin")
DIGITAL_PAYMENT_INSTRUCTIONS = env("DIGITAL_PAYMENT_INSTRUCTIONS", default="")
DIGITAL_PAYMENT_REVIEW_HOURS = env.int("DIGITAL_PAYMENT_REVIEW_HOURS", default=2)
DIGITAL_DOWNLOAD_LINK_DAYS = env.int("DIGITAL_DOWNLOAD_LINK_DAYS", default=7)
DIGITAL_DOWNLOAD_MAX_DOWNLOADS = env.int("DIGITAL_DOWNLOAD_MAX_DOWNLOADS", default=5)
if min(
    DIGITAL_PAYMENT_REVIEW_HOURS,
    DIGITAL_DOWNLOAD_LINK_DAYS,
    DIGITAL_DOWNLOAD_MAX_DOWNLOADS,
) < 1:
    raise ImproperlyConfigured(
        "Digital payment review and download limits must be positive integers."
    )

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "gold-rogers-cache"}}
CMS_MAX_IMAGE_MB = env.int("CMS_MAX_IMAGE_MB", default=8)
CMS_MAX_VIDEO_MB = env.int("CMS_MAX_VIDEO_MB", default=25)
UNFOLD = {
    "SITE_TITLE": "Gold Rogers Admin",
    "SITE_HEADER": "Gold Rogers",
    "SITE_SYMBOL": "anchor",
    "STYLES": [f"{STATIC_URL}css/admin-layout.css?v=sidebar-flow-2"],
    "SCRIPTS": [f"{STATIC_URL}js/unfold-csp.js"],
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {"title": "Appearance", "separator": True, "items": [
                {"title": "Themes", "icon": "palette", "link": f"/{ADMIN_URL}/cms/theme/"},
                {"title": "Site Settings", "icon": "settings", "link": f"/{ADMIN_URL}/cms/sitesettings/"},
                {"title": "Media Library", "icon": "perm_media", "link": f"/{ADMIN_URL}/cms/mediaasset/"},
                {"title": "Menus", "icon": "menu", "link": f"/{ADMIN_URL}/cms/menuitem/"},
            ]},
            {"title": "Pages", "separator": True, "items": [
                {"title": "Pages", "icon": "article", "link": f"/{ADMIN_URL}/cms/page/"},
                {"title": "Sections", "icon": "view_quilt", "link": f"/{ADMIN_URL}/cms/section/"},
                {"title": "Cards", "icon": "dashboard", "link": f"/{ADMIN_URL}/cms/card/"},
                {"title": "FAQs", "icon": "help", "link": f"/{ADMIN_URL}/cms/faqitem/"},
            ]},
            {"title": "Shop", "separator": True, "items": [
                {"title": "Products", "icon": "devices", "link": f"/{ADMIN_URL}/shop/product/"},
                {"title": "Categories", "icon": "category", "link": f"/{ADMIN_URL}/shop/category/"},
            ]},
            {"title": "Services", "separator": True, "items": [
                {"title": "Services", "icon": "design_services", "link": f"/{ADMIN_URL}/services/service/"},
            ]},
            {"title": "Emails and Redirects", "separator": True, "items": [
                {"title": "Email templates", "icon": "mail", "link": f"/{ADMIN_URL}/cms/emailtemplate/"},
                {"title": "Redirects", "icon": "forward", "link": f"/{ADMIN_URL}/cms/redirect/"},
            ]},
            {"title": "Orders and Quotes", "separator": True, "items": [
                {"title": "Orders", "icon": "local_shipping", "link": f"/{ADMIN_URL}/orders/order/"},
                {"title": "Quote requests", "icon": "request_quote", "link": f"/{ADMIN_URL}/services/quoterequest/"},
            ]},
            {"title": "Users", "separator": True, "items": [
                {"title": "Users", "icon": "people", "link": f"/{ADMIN_URL}/auth/user/"},
                {"title": "Groups", "icon": "groups", "link": f"/{ADMIN_URL}/auth/group/"},
            ]},
        ],
    },
    "COLORS": {
        "primary": {
            "50": "255 250 230", "100": "255 243 194", "200": "255 224 112", "300": "255 207 54",
            "400": "250 194 31", "500": "242 185 31", "600": "217 158 11", "700": "173 120 0",
            "800": "122 83 0", "900": "80 53 0", "950": "43 28 0",
        },
    },
}
