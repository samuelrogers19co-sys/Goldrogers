"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic import TemplateView
from apps.core import views as core_views
from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8
    def items(self):
        return ["core:home", "shop:list", "services:list", "core:about", "core:contact", "core:faq"]
    def location(self, item):
        return reverse(item)

sitemaps = {"static": StaticSitemap()}

admin.site.site_header = "Gold Rogers Admin"
admin.site.site_title = "Gold Rogers Admin"
admin.site.index_title = "Gold Rogers Management"

urlpatterns = [
    path(settings.ADMIN_URL + "/", admin.site.urls),
    path("", include("apps.core.urls")),
    path("pages/", include("apps.cms.urls")),
    path("services/", include("apps.services.urls")),
    path("shop/", include("apps.shop.urls")),
    path("cart/", include("apps.cart.urls")),
    path("checkout/", include("apps.orders.urls")),
    path("robots.txt", core_views.robots, name="robots"),
    path(
    "sitemap.xml",
    sitemap,
    {"sitemaps": sitemaps},
    name="django.contrib.sitemaps.views.sitemap",
),
    path("404/", core_views.not_found_preview),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
