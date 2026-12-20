from django.conf import settings
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.template import Context, Template
from apps.cms.models import EmailTemplate, Page, SiteSettings
from apps.cms.views import _render_page
from .models import Service, QuoteRequest

import re


def service_list(request):
    page = Page.objects.filter(slug="services", is_published=True).first()
    if page and page.sections.filter(is_visible=True).exists():
        return _render_page(request, page)
    return render(request, "services/list.html", {"services": Service.objects.filter(active=True)})


def service_detail(request, slug):
    service = get_object_or_404(Service, slug=slug, active=True)
    return render(request, "services/detail.html", {"service": service})


def quote(request):
    if request.method == "POST":
        if request.POST.get("website"):
            return render(request, "services/quote.html", {"submitted": True})
        phone = request.POST.get("phone", "")
        if not re.match(r"^(?:\+254|254|0)(?:1|7)\d{8}$", phone):
            error = SiteSettings.load().get_labels()["invalid_phone"]
            return render(request, "services/quote.html", {"error": error, "services": Service.objects.filter(active=True)})
        quote_request = QuoteRequest.objects.create(
            name=request.POST["name"], phone=phone, email=request.POST.get("email", ""),
            service_id=request.POST.get("service") or None,
            budget_range=request.POST.get("budget_range", ""), message=request.POST["message"],
        )
        template = EmailTemplate.objects.filter(key="quote_owner", active=True).first()
        subject = template.subject if template else "New Gold Rogers quote request"
        body = template.body if template else f"{quote_request.name}\n{quote_request.phone}\n{quote_request.message}"
        context = Context({"quote": quote_request}, autoescape=False)
        recipients = [
            address.strip()
            for address in SiteSettings.load().order_email_recipients.split(",")
            if address.strip()
        ] or [settings.OWNER_EMAIL]
        send_mail(Template(subject).render(context), Template(body).render(context), settings.DEFAULT_FROM_EMAIL, recipients)
        return render(request, "services/quote_success.html", {"quote": quote_request})
    return render(request, "services/quote.html", {"services": Service.objects.filter(active=True)})

# Create your views here.
