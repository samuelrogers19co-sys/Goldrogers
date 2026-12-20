import hashlib
import re
from pathlib import Path
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.template import Context, Template

from apps.cms.models import EmailTemplate, SiteSettings
from apps.shop.models import Product
from apps.shop.storage import DigitalProductStorage
from .digital import build_download_url, create_download_grants, send_download_email
from .models import DeliveryArea, DownloadGrant, Order, OrderItem


def _render_email(key, fallback_subject, fallback_body, context):
    template = EmailTemplate.objects.filter(key=key, active=True).first()
    subject = template.subject if template else fallback_subject
    body = template.body if template else fallback_body
    django_context = Context(context, autoescape=False)
    return Template(subject).render(django_context), Template(body).render(django_context)


def _checkout_data(request, error=None):
    cart = request.session.get("cart", {})
    items = []
    subtotal = 0
    for product_id, quantity in cart.items():
        product = Product.objects.filter(
            id=product_id,
            active=True,
            listing_type__in=Product.CART_LISTING_TYPES,
        ).first()
        if product:
            quantity = int(quantity)
            subtotal += product.price * quantity
            items.append((product, quantity))
    has_digital = any(product.is_digital for product, _ in items)
    has_paid_digital = any(
        product.listing_type == "digital_paid" for product, _ in items
    )
    requires_delivery = any(not product.is_digital for product, _ in items)
    digital_file_missing = any(
        product.is_digital and not product.digital_file.name
        for product, _ in items
    )
    return {
        "areas": DeliveryArea.objects.filter(active=True),
        "items": items,
        "subtotal": subtotal,
        "has_digital": has_digital,
        "has_paid_digital": has_paid_digital,
        "requires_delivery": requires_delivery,
        "digital_file_missing": digital_file_missing,
        "payment_instructions": settings.DIGITAL_PAYMENT_INSTRUCTIONS,
        "error": error,
    }


def _render_checkout_error(request, message):
    labels = SiteSettings.load().get_labels()
    return render(request, "orders/checkout.html", _checkout_data(request, labels[message]))


def _send_order_notifications(order, item_summary, download_url):
    site_settings = SiteSettings.load()
    recipients = [
        address.strip()
        for address in site_settings.order_email_recipients.split(",")
        if address.strip()
    ] or [settings.OWNER_EMAIL]
    context = {
        "order": order,
        "items": item_summary,
        "subtotal": f"{order.subtotal:,.0f}",
    }

    if order.payment_status == "pending":
        owner_subject = f"Digital payment needs verification — {order.reference}"
        owner_message = (
            f"New order {order.reference}\nName: {order.full_name}\n"
            f"Phone: {order.phone}\nEmail: {order.email}\nItems:\n"
            + "\n".join(item_summary)
            + f"\nSubtotal: KES {order.subtotal:,.0f}"
            + f"\nM-Pesa transaction reference: {order.payment_reference}"
            + "\nVerify the payment manually in the M-Pesa statement. "
            "The two-hour review target is not an automatic payment confirmation."
        )
        customer_subject = f"Payment verification started — {order.reference}"
        customer_message = (
            f"We received your order {order.reference} and M-Pesa transaction "
            f"reference {order.payment_reference}. Payment is not yet verified. "
            f"We aim to review it within {settings.DIGITAL_PAYMENT_REVIEW_HOURS} hours. "
            "Digital download links are sent only after staff confirms the payment."
        )
    else:
        owner_subject, owner_message = _render_email(
            "order_owner",
            f"Gold Rogers order {order.reference}",
            f"New {order.reference} request\nName: {order.full_name}\nPhone: {order.phone}\nItems:\n"
            + "\n".join(item_summary)
            + "\nSubtotal: KES "
            + f"{order.subtotal:,.0f}",
            context,
        )
        if order.has_digital_items:
            customer_subject = f"Your Gold Rogers digital order — {order.reference}"
            customer_message = (
                f"We received your digital order {order.reference}. "
                "Any free download links are sent in a separate email. "
                "For physical items in this order, delivery details will be confirmed on WhatsApp."
            )
        else:
            customer_subject, customer_message = _render_email(
                "order_customer",
                f"Your Gold Rogers request {order.reference}",
                "We received your request. Delivery fees and stock will be confirmed on WhatsApp before payment.",
                context,
            )

    if not send_mail(
        owner_subject, owner_message, settings.DEFAULT_FROM_EMAIL, recipients,
        fail_silently=False,
    ):
        raise RuntimeError(f"Could not send the owner notification for {order.reference}.")

    if order.email:
        if not send_mail(
            customer_subject, customer_message, settings.DEFAULT_FROM_EMAIL, [order.email],
            fail_silently=False,
        ):
            raise RuntimeError(f"Could not send the customer receipt for {order.reference}.")

    if order.payment_status == "not_required":
        free_grants = create_download_grants(order, ("digital_free",))
        if free_grants:
            send_download_email(order, free_grants, download_url)


def checkout(request):
    data = _checkout_data(request)
    items = data["items"]
    if request.method == "POST":
        if request.POST.get("website"):
            return redirect("orders:success")
        if not items:
            return redirect("cart:detail")
        if data["digital_file_missing"]:
            return _render_checkout_error(request, "digital_file_unavailable")
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        name = request.POST.get("full_name", "").strip()
        phone_is_valid = not phone or re.match(r"^(?:\+254|254|0)(?:1|7)\d{8}$", phone)
        if data["requires_delivery"] and not phone:
            return _render_checkout_error(request, "phone_required")
        if not phone_is_valid:
            return _render_checkout_error(request, "invalid_phone")
        if not name:
            return _render_checkout_error(request, "name_required")
        if data["has_digital"] and not email:
            return _render_checkout_error(request, "digital_email_required")
        if email:
            try:
                validate_email(email)
            except ValidationError:
                return _render_checkout_error(request, "invalid_email")

        areas = DeliveryArea.objects.filter(active=True)
        area = None
        if data["requires_delivery"]:
            area = areas.filter(pk=request.POST.get("delivery_area")).first()
            if not area:
                return _render_checkout_error(request, "delivery_area_required")
            if not request.POST.get("payment_confirmed"):
                return _render_checkout_error(request, "payment_confirmation_required")

        payment_reference = ""
        if data["has_paid_digital"]:
            if not settings.DIGITAL_PAYMENT_INSTRUCTIONS.strip():
                return _render_checkout_error(request, "digital_payment_unavailable")
            payment_reference = request.POST.get("payment_reference", "").strip().upper()
            if not payment_reference:
                return _render_checkout_error(request, "payment_reference_required")
            if len(payment_reference) > 80:
                return _render_checkout_error(request, "payment_reference_invalid")
            if Order.objects.filter(payment_reference=payment_reference).exists():
                return _render_checkout_error(request, "payment_reference_used")

        key = "checkout-" + request.META.get("REMOTE_ADDR", "unknown")
        if cache.get(key):
            return _render_checkout_error(request, "checkout_wait")

        try:
            with transaction.atomic():
                order = Order.objects.create(
                    full_name=name,
                    phone=phone,
                    email=email,
                    delivery_area=area,
                    address=request.POST.get("address", "").strip(),
                    preferred_date=request.POST.get("preferred_date") or None,
                    preferred_time=request.POST.get("preferred_time") or None,
                    notes=request.POST.get("notes", "").strip(),
                    subtotal=data["subtotal"],
                    payment_status="pending" if data["has_paid_digital"] else "not_required",
                    payment_reference=payment_reference,
                    payment_review_due_at=(
                        timezone.now()
                        + timedelta(hours=settings.DIGITAL_PAYMENT_REVIEW_HOURS)
                        if data["has_paid_digital"] else None
                    ),
                )
                summary = []
                for product, quantity in items:
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        listing_type=product.listing_type,
                        product_name=product.name,
                        unit_price=product.price,
                        quantity=quantity,
                        digital_file_name=product.digital_file.name if product.is_digital else "",
                    )
                    summary.append(f"{quantity} x {product.name}")

                download_url = lambda token: build_download_url(request, token)
                _send_order_notifications(order, summary, download_url)
        except IntegrityError:
            return _render_checkout_error(request, "payment_reference_used")

        request.session["cart"] = {}
        request.session["last_order"] = order.id
        request.session.modified = True
        cache.set(key, True, 60)
        return redirect("orders:success")
    return render(request, "orders/checkout.html", data)


def success(request):
    order = Order.objects.filter(id=request.session.get("last_order")).prefetch_related("items").first()
    if not order:
        return redirect("cart:detail")
    return render(request, "orders/success.html", {"order": order})


def download(_request, token):
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    with transaction.atomic():
        grant = get_object_or_404(
            DownloadGrant.objects.select_for_update().select_related("order_item__order"),
            token_hash=token_hash,
        )
        order = grant.order_item.order
        if (
            grant.revoked_at
            or grant.expires_at <= timezone.now()
            or grant.download_count >= grant.max_downloads
            or order.status == "cancelled"
            or (
                order.payment_status != "verified"
                and order.payment_status != "not_required"
            )
        ):
            return HttpResponse("This download link is no longer available.", status=410)
        if not grant.order_item.digital_file_name:
            return HttpResponse("The requested download is unavailable.", status=404)
        file_handle = DigitalProductStorage().open(grant.order_item.digital_file_name, "rb")
        grant.download_count += 1
        grant.save(update_fields=("download_count",))

    return FileResponse(
        file_handle,
        as_attachment=True,
        filename=Path(grant.order_item.digital_file_name).name,
        content_type="application/octet-stream",
    )
