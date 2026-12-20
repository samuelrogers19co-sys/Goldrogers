import csv
from django.contrib import admin
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from urllib.parse import quote
from .digital import build_download_url, reject_order_payment, verify_and_release_paid_order
from .models import DeliveryArea, DownloadGrant, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product",
        "listing_type",
        "product_name",
        "unit_price",
        "quantity",
        "digital_file_name",
    )


@admin.register(DeliveryArea)
class DeliveryAreaAdmin(ModelAdmin):
    list_display = ("name", "sort_order", "active")
    list_editable = ("sort_order", "active")


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = (
        "reference",
        "full_name",
        "phone",
        "status",
        "payment_status",
        "subtotal",
        "created_at",
        "whatsapp",
    )
    list_filter = ("status", "payment_status", "created_at")
    search_fields = ("reference", "full_name", "phone", "email", "payment_reference")
    inlines = [OrderItemInline]
    actions = ("export_csv", "verify_digital_payment", "reject_digital_payment")
    readonly_fields = (
        "reference",
        "payment_reference",
        "payment_status",
        "payment_review_due_at",
        "payment_verified_at",
        "payment_verified_by",
        "subtotal",
        "created_at",
    )

    def whatsapp(self, obj):
        phone = "".join(c for c in obj.phone if c.isdigit()).lstrip("0")
        if len(phone) == 9:
            phone = "254" + phone
        message = quote(f"Hello Gold Rogers, I am following up on order {obj.reference}.")
        return format_html('<a href="https://wa.me/{}?text={}" target="_blank" rel="noopener">WhatsApp</a>', phone, message)

    @admin.action(description="Verify M-Pesa payment and release downloads")
    def verify_digital_payment(self, request, queryset):
        for order in queryset:
            download_url = lambda token: build_download_url(request, token)
            try:
                count = verify_and_release_paid_order(order.pk, request.user, download_url)
            except ValidationError as error:
                self.message_user(
                    request,
                    f"{order.reference}: {error.messages[0]}",
                    level=messages.ERROR,
                )
            else:
                self.message_user(
                    request,
                    f"{order.reference}: verified and {count} download link(s) emailed.",
                    level=messages.SUCCESS,
                )

    @admin.action(description="Reject selected unverified M-Pesa payments")
    def reject_digital_payment(self, request, queryset):
        for order in queryset:
            try:
                reject_order_payment(order.pk)
            except ValidationError as error:
                self.message_user(
                    request,
                    f"{order.reference}: {error.messages[0]}",
                    level=messages.ERROR,
                )
            else:
                self.message_user(
                    request,
                    f"{order.reference}: payment rejected; customer notified where an email was provided.",
                    level=messages.WARNING,
                )

    @admin.action(description="Export selected orders to CSV")
    def export_csv(self, _request, queryset):
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="gold-rogers-orders.csv"'
        writer = csv.writer(response)
        writer.writerow([
            "Reference",
            "Name",
            "Phone",
            "Status",
            "Payment status",
            "M-Pesa transaction reference",
            "Subtotal",
            "Created",
        ])
        for order in queryset:
            writer.writerow([
                order.reference,
                order.full_name,
                order.phone,
                order.status,
                order.payment_status,
                order.payment_reference,
                order.subtotal,
                order.created_at,
            ])
        return response


@admin.register(DownloadGrant)
class DownloadGrantAdmin(ModelAdmin):
    list_display = ("order_item", "created_at", "expires_at", "download_count", "max_downloads", "revoked_at")
    list_filter = ("created_at", "expires_at", "revoked_at")
    search_fields = ("order_item__product_name", "order_item__order__reference", "order_item__order__email")
    readonly_fields = (
        "order_item",
        "token_hash",
        "created_at",
        "expires_at",
        "max_downloads",
        "download_count",
        "revoked_at",
    )
    actions = ("revoke_downloads",)

    @admin.action(description="Revoke selected download links")
    def revoke_downloads(self, request, queryset):
        revoked = queryset.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())
        self.message_user(
            request,
            f"{revoked} download link(s) revoked.",
            level=messages.SUCCESS,
        )

# Register your models here.
