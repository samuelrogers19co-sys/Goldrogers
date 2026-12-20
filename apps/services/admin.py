from django.contrib import admin
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from .models import Service, ServicePackage, QuoteRequest


class ServicePackageInline(admin.TabularInline):
    model = ServicePackage
    extra = 1


@admin.register(Service)
class ServiceAdmin(ModelAdmin):
    list_display = ("title", "order", "active", "view_on_site")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ServicePackageInline]

    def view_on_site(self, obj):
        return format_html('<a href="{}" target="_blank" rel="noopener">View on site</a>', obj.get_absolute_url())
    view_on_site.short_description = "Page preview"


@admin.register(QuoteRequest)
class QuoteRequestAdmin(ModelAdmin):
    list_display = ("name", "phone", "service", "created_at", "handled")
    list_filter = ("handled", "service")

# Register your models here.
