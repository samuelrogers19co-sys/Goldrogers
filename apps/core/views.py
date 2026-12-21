from django.http import HttpResponse
from django.shortcuts import render
from apps.shop.models import Category, Product
from apps.services.models import Service
from .models import LegalPage
from apps.cms.models import FAQItem, Page
from apps.cms.views import _render_page, home_from_cms


def home(request):
    cms_response = home_from_cms(request)
    if cms_response:
        return cms_response
    return render(request, "core/home.html", {
        "categories": Category.objects.filter(active=True)[:8],
        "latest_products": Product.objects.filter(active=True).select_related("category").prefetch_related("images")[:8],
        "services": Service.objects.filter(active=True)[:6],
    })


def about(request):
    page = Page.objects.filter(slug="about", is_published=True).first()
    if page and page.sections.filter(is_visible=True).exists():
        return _render_page(request, page)
    return render(request, "core/about.html")


def contact(request):
    page = Page.objects.filter(slug="contact", is_published=True).first()
    if page and page.sections.filter(is_visible=True).exists():
        return _render_page(request, page)
    return render(request, "core/contact.html")


def faq(request):
    page = Page.objects.filter(slug="faq", is_published=True).first()
    if page and page.sections.filter(is_visible=True).exists():
        return _render_page(request, page)
    return render(request, "core/faq.html", {"faqs": FAQItem.objects.filter(active=True)})


def legal(request, slug):
    page = Page.objects.filter(slug=slug, is_published=True).first()
    if page and page.sections.filter(is_visible=True).exists():
        return _render_page(request, page)
    page = LegalPage.objects.filter(slug=slug).first()
    return render(request, "core/legal.html", {"page": page, "legal_slug": slug})


def robots(request):
    return HttpResponse("User-agent: *\nAllow: /\nSitemap: https://goldrogers.pythonanywhere.com/sitemap.xml\n", content_type="text/plain")


def not_found_preview(request):
    return render(request, "404.html", status=404)

# Create your views here.
