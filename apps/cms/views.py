from django.shortcuts import get_object_or_404, render
from apps.shop.models import Category, Product
from apps.services.models import Service
from .models import FAQItem, Page, SiteSettings, Testimonial


def _render_page(request, page):
    sections = page.sections.filter(is_visible=True).prefetch_related("cards")
    for section in sections:
        section.cms_cards = section.cards.filter(is_visible=True)
        products = Product.objects.filter(active=True).select_related("category").prefetch_related("images")
        if section.category_id:
            products = products.filter(category=section.category)
        section.cms_products = products[:section.product_count]
        section.cms_categories = Category.objects.filter(active=True)[:8]
        section.cms_services = Service.objects.filter(active=True)[:6]
        section.cms_faqs = FAQItem.objects.filter(active=True)[:12]
        section.cms_testimonials = Testimonial.objects.filter(active=True)[:8]
    return render(request, "cms/page.html", {"page": page, "sections": sections})


def page_detail(request, slug):
    page = get_object_or_404(Page, slug=slug, is_published=True)
    return _render_page(request, page)


def home_from_cms(request):
    settings = SiteSettings.load()
    page = settings.home_page if settings.home_page_id and settings.home_page.is_published else None
    if page is None:
        page = Page.objects.filter(slug="home", is_published=True).first()
    if not page or not page.sections.filter(is_visible=True).exists():
        return None
    return _render_page(request, page)
