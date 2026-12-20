import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import DownloadGrant, Order


def build_download_url(request, token):
    scheme = "https" if request.is_secure() or not settings.DEBUG else "http"
    path = reverse("orders:download", kwargs={"token": token})
    return f"{scheme}://{request.get_host()}{path}"


def create_download_grants(order, listing_types):
    grants = []
    items = order.items.filter(
        listing_type__in=listing_types,
        digital_file_name__gt="",
    )
    expected_count = order.items.filter(listing_type__in=listing_types).count()
    if not expected_count:
        return []
    if items.count() != expected_count:
        raise ValidationError("A digital order item is missing its private file.")

    for item in items:
        token = secrets.token_urlsafe(32)
        grant = DownloadGrant.objects.create(
            order_item=item,
            token_hash=hashlib.sha256(token.encode("utf-8")).hexdigest(),
            expires_at=timezone.now() + timedelta(days=settings.DIGITAL_DOWNLOAD_LINK_DAYS),
            max_downloads=settings.DIGITAL_DOWNLOAD_MAX_DOWNLOADS,
        )
        grants.append((item, token, grant))
    return grants


def send_download_email(order, grants, download_url):
    lines = [
        f"Your secure download links for order {order.reference}:",
        "",
    ]
    for item, token, grant in grants:
        lines.append(f"{item.product_name}: {download_url(token)}")
        lines.append(
            f"Available until {grant.expires_at:%Y-%m-%d %H:%M %Z}; "
            f"up to {grant.max_downloads} downloads."
        )
        lines.append("")

    sent = send_mail(
        f"Your Gold Rogers downloads — {order.reference}",
        "\n".join(lines),
        settings.DEFAULT_FROM_EMAIL,
        [order.email],
        fail_silently=False,
    )
    if not sent:
        raise RuntimeError(f"Could not send digital download links for {order.reference}.")


def verify_and_release_paid_order(order_id, user, download_url):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.payment_status != "pending":
            raise ValidationError("Only orders awaiting payment verification can be released.")
        if order.status == "cancelled":
            raise ValidationError("Cancelled orders cannot receive download access.")
        if not order.email:
            raise ValidationError("The order needs a customer email before downloads can be released.")
        if not order.items.filter(listing_type="digital_paid").exists():
            raise ValidationError("This order has no paid digital items to release.")

        grants = create_download_grants(order, ("digital_paid", "digital_free"))
        order.payment_status = "verified"
        order.payment_verified_at = timezone.now()
        order.payment_verified_by = user
        order.save(
            update_fields=("payment_status", "payment_verified_at", "payment_verified_by")
        )
        send_download_email(order, grants, download_url)
        return len(grants)


def reject_order_payment(order_id):
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order_id)
        if order.payment_status != "pending":
            raise ValidationError("Only orders awaiting payment verification can be rejected.")
        order.payment_status = "rejected"
        order.save(update_fields=("payment_status",))
        if not order.email:
            return

        review_note = order.payment_review_notes.strip()
        message = (
            f"We could not verify the M-Pesa payment for order {order.reference}. "
            f"{review_note or 'Please contact Gold Rogers on WhatsApp with your order reference.'}"
        )
        sent = send_mail(
            f"Payment needs attention — {order.reference}",
            message,
            settings.DEFAULT_FROM_EMAIL,
            [order.email],
            fail_silently=False,
        )
        if not sent:
            raise RuntimeError(f"Could not send the payment review notice for {order.reference}.")
