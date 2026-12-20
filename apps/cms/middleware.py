import re
import secrets

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import render

from .models import SiteSettings


class CSPNonceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        response = self.get_response(request)
        nonce = request.csp_nonce
        if response.get("Content-Type", "").startswith("text/html"):
            response.content = re.sub(
                rb"<style(?=\s|>)(?![^>]*\bnonce\s*=)",
                f'<style nonce="{nonce}"'.encode("ascii"),
                response.content,
                flags=re.IGNORECASE,
            )
            admin_prefix = f"/{settings.ADMIN_URL.strip('/')}/"
            if request.path.startswith(admin_prefix):
                response.content = re.sub(
                    rb'x-data="theme\([^"]*\)"',
                    b'x-data="theme"',
                    response.content,
                    flags=re.IGNORECASE,
                )
        response["Content-Security-Policy"] = (
            "default-src 'self'; "
            f"style-src 'self' 'nonce-{nonce}'; style-src-attr 'unsafe-inline'; "
            "script-src 'self'; img-src 'self' data: https:; "
            "media-src 'self' https:; font-src 'self' data:; "
            "frame-src https://www.google.com https://www.youtube-nocookie.com; object-src 'none'; base-uri 'self'"
        )
        return response


class SiteMaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        admin_prefix = f"/{settings.ADMIN_URL.strip('/')}/"
        if request.path.startswith(admin_prefix) or getattr(request.user, "is_staff", False):
            return self.get_response(request)
        site_settings = cache.get("cms_site_settings")
        if site_settings is None:
            site_settings = SiteSettings.load()
        if site_settings.maintenance_mode:
            return render(
                request,
                "cms/maintenance.html",
                {"site_settings": site_settings},
                status=503,
            )
        return self.get_response(request)
