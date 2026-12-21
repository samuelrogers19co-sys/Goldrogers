from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.core.files import File
from django.core.management import BaseCommand, call_command
from django.db import transaction
from django.db import models

from apps.orders.models import DeliveryArea
from apps.services.models import Service
from apps.cms.models import (
    Card, EmailTemplate, FAQItem, MediaAsset, MenuItem, Page, Palette,
    Section, SiteSettings, Theme,
)


PALETTES = {
    "Navy Dark": {"primary": "#F2B91F", "secondary": "#A9D8F0", "background": "#081428", "surface": "#0B1B38", "text": "#E8EEF8", "muted_text": "#9FB0C8", "border": "#FFFFFF", "link": "#A9D8F0", "success": "#58D68D", "warning": "#F2B91F", "danger": "#FF7A7A", "button_text_color_on_primary": "#081428"},
    "Ice Light": {"primary": "#F2B91F", "secondary": "#6FB6DE", "background": "#EEF5FB", "surface": "#FFFFFF", "text": "#081428", "muted_text": "#4C627C", "border": "#081428", "link": "#23658D", "success": "#18794E", "warning": "#9A6800", "danger": "#B42318", "button_text_color_on_primary": "#081428"},
    "Midnight Dark": {"primary": "#F2B91F", "secondary": "#D6B55B", "background": "#070A12", "surface": "#171D2A", "text": "#F5F6F8", "muted_text": "#B4BECC", "border": "#FFFFFF", "link": "#E9D38A", "success": "#68D391", "warning": "#F2B91F", "danger": "#FF8C8C", "button_text_color_on_primary": "#081428"},
    "Midnight Light": {"primary": "#D99E0B", "secondary": "#856B2F", "background": "#F6F3EB", "surface": "#FFFFFF", "text": "#19170F", "muted_text": "#575343", "border": "#19170F", "link": "#70530A", "success": "#18794E", "warning": "#8A5E00", "danger": "#B42318", "button_text_color_on_primary": "#081428"},
    "Ocean Dark": {"primary": "#28C5B5", "secondary": "#79E2D6", "background": "#071B22", "surface": "#10313A", "text": "#E8F7F6", "muted_text": "#A6C6C8", "border": "#FFFFFF", "link": "#79E2D6", "success": "#71D99C", "warning": "#F2C14E", "danger": "#FF8C8C", "button_text_color_on_primary": "#062226"},
    "Ocean Light": {"primary": "#26B7A7", "secondary": "#147C75", "background": "#E7F7F5", "surface": "#FFFFFF", "text": "#082226", "muted_text": "#416467", "border": "#082226", "link": "#08786B", "success": "#18794E", "warning": "#8A5E00", "danger": "#B42318", "button_text_color_on_primary": "#062226"},
    "Royal Dark": {"primary": "#F2B91F", "secondary": "#C1A3FF", "background": "#130C27", "surface": "#24183D", "text": "#F4EEFF", "muted_text": "#C1B5D9", "border": "#FFFFFF", "link": "#C1A3FF", "success": "#65D49B", "warning": "#F2B91F", "danger": "#FF8C8C", "button_text_color_on_primary": "#081428"},
    "Royal Light": {"primary": "#E3AA13", "secondary": "#7042B5", "background": "#F6F0FF", "surface": "#FFFFFF", "text": "#1D1333", "muted_text": "#5D5271", "border": "#1D1333", "link": "#6137A6", "success": "#18794E", "warning": "#8A5E00", "danger": "#B42318", "button_text_color_on_primary": "#081428"},
}

class Command(BaseCommand):
    help = "Create or refresh editable Gold Rogers pages, menus and theme presets."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("seed_demo", verbosity=0)
        palettes = {
            name: Palette.objects.update_or_create(name=name, defaults=colors)[0]
            for name, colors in PALETTES.items()
        }
        presets = [
            ("Gold Rogers Navy", "Navy Dark", "Ice Light"),
            ("Ice Light", "Midnight Dark", "Ice Light"),
            ("Midnight Gold", "Midnight Dark", "Midnight Light"),
            ("Ocean Teal", "Ocean Dark", "Ocean Light"),
            ("Royal Purple and Gold", "Royal Dark", "Royal Light"),
        ]
        for index, (name, dark, light) in enumerate(presets):
            theme, _ = Theme.objects.update_or_create(
                name=name,
                defaults={
                    "dark_palette": palettes[dark],
                    "light_palette": palettes[light],
                    "is_active": index == 0,
                    "heading_font": "Poppins",
                    "body_font": "Inter",
                    "sidebar_tint": "#0B1B38",
                    "sidebar_glow_color": "#F2B91F",
                },
            )
            if index == 0:
                theme.activate()

        pages_data = [
            ("Home", "home", "Tech that works. Solutions that grow.", "Digital products, physical tech gadgets and services, served locally by Gold Rogers.", "landing", 0),
            ("About", "about", "About Gold Rogers", "Digital solutions and quality technology products for Kakuma.", "standard", 1),
            ("Contact", "contact", "Let's talk", "Reach Gold Rogers in Kakuma, Kenya.", "standard", 2),
            ("FAQ", "faq", "Frequently asked questions", "Answers about ordering, delivery and payment.", "standard", 3),
            ("Privacy Policy", "privacy-policy", "Privacy Policy", "How Gold Rogers looks after customer information.", "legal", 4),
            ("Terms & Conditions", "terms-and-conditions", "Terms & Conditions", "Terms for requests, pickup, delivery and payment.", "legal", 5),
            ("Services", "services", "Digital Solutions", "Web design, branding and practical digital support.", "standard", 6),
        ]
        pages = {}
        for title, slug, heading, subheading, template, order in pages_data:
            defaults = {
                "title": title,
                "hero_heading": heading,
                "hero_subheading": subheading,
                "template": template,
                "is_published": True,
                "order": order,
            }
            if slug == "home":
                defaults.update({
                    "button_one_label": "Shop Products",
                    "button_one_link": "/shop/",
                    "button_two_label": "Get a Free Quote",
                    "button_two_link": "/services/quote/",
                })
            pages[slug], _ = Page.objects.update_or_create(
                slug=slug,
                defaults=defaults,
            )

        site_settings, _ = SiteSettings.objects.get_or_create(pk=1)
        logo_path = Path(settings.BASE_DIR, "static", "img", "logo.jpg")
        if logo_path.exists() and not site_settings.logo_full_id:
            asset = MediaAsset.objects.filter(title="Gold Rogers brand logo").first()
            if asset is None:
                asset = MediaAsset(title="Gold Rogers brand logo", kind=MediaAsset.IMAGE, alt_text="Gold Rogers logo")
                with logo_path.open("rb") as logo:
                    asset.file.save("gold-rogers-logo.jpg", File(logo), save=True)
                asset.save()
            site_settings.logo_full = asset
            site_settings.logo_monogram = asset
            site_settings.favicon = asset
        site_settings.home_page = pages["home"]
        site_settings.save()

        self._seed_home(pages["home"])
        self._seed_static_pages(pages)
        self._seed_menus(pages)
        self._seed_faqs()
        self._seed_areas()
        self._seed_emails()
        self._seed_groups()
        self.stdout.write(self.style.SUCCESS("CMS pages, menus, theme presets and default content are ready to edit."))

    def _section(self, page, kind, heading, **defaults):
        return Section.objects.update_or_create(
            page=page, section_type=kind, heading=heading, defaults={"is_visible": True, **defaults}
        )[0]

    def _card(self, section, title, text, order, **defaults):
        return Card.objects.update_or_create(
            section=section, title=title, defaults={"text": text, "order": order, "is_visible": True, **defaults}
        )[0]

    def _seed_home(self, home):
        trust = self._section(home, "trust", "Ordering you can trust", eyebrow="Local, clear, convenient", columns=4, order=1)
        for index, text in enumerate((
            "WhatsApp ordering",
            "Pickup in Kakuma",
            "Pay on delivery with Lipa na M-Pesa",
            "Warranty in writing",
        )):
            self._card(trust, text, "", index, icon="bi-check-circle")

        self._section(home, "categories", "Featured categories", eyebrow="Browse products", columns=4, order=2)
        Section.objects.filter(page=home, section_type="latest_products", heading="Latest gadgets").update(heading="Latest products")
        self._section(home, "latest_products", "Latest products", eyebrow="Fresh arrivals", columns=4, order=3, product_count=8)
        self._section(home, "services", "How we can help", eyebrow="Digital expertise", columns=3, order=4)
        why = self._section(home, "card_grid", "Why choose us", columns=4, order=5)
        for index, (title, text) in enumerate((
            ("Local service", "Personal support in Kakuma."),
            ("Clear pricing", "Stock and delivery fees confirmed first."),
            ("Easy payment", "Lipa na M-Pesa on delivery or pickup."),
            ("Written warranty", "Product terms confirmed clearly."),
        )):
            self._card(why, title, text, index)
        steps = self._section(home, "steps", "How ordering works", columns=4, order=6)
        for index, (title, text) in enumerate((
            ("Choose", "Find a product or service."),
            ("Request", "Add items or send a quote."),
            ("Confirm", "We confirm stock and fee on WhatsApp."),
            ("Pay", "Use Lipa na M-Pesa on delivery or pickup."),
        )):
            self._card(steps, title, text, index, badge_text=str(index + 1))
        Section.objects.filter(page=home, section_type="cta", heading="Need a gadget or digital solution?").update(heading="Looking for a product or digital solution?")
        cta = self._section(home, "cta", "Looking for a product or digital solution?", subheading="Talk to Gold Rogers directly on WhatsApp.", order=7)
        self._card(cta, "Chat on WhatsApp", "", 0, link_label="Chat on WhatsApp", link_url="https://wa.me/254708207599?text=Hello%20Gold%20Rogers")

    def _seed_static_pages(self, pages):
        self._section(pages["about"], "text_image", "Gold Rogers", body="Gold Rogers provides software, datasets, templates, other digital assets and physical technology products to customers in Kakuma and surrounding areas. We help customers choose the right product, confirm availability clearly, and arrange pickup or delivery for physical goods. We also support businesses with web design, branding and other digital services.", order=1)
        self._section(pages["contact"], "contact", "Contact details", order=1)
        self._section(pages["faq"], "faq", "Frequently asked questions", order=1)
        self._section(pages["privacy-policy"], "text_image", "Privacy Policy", body="Gold Rogers collects the contact and order information you submit so we can confirm availability, delivery and payments. We process data under the Kenya Data Protection Act 2019 for service delivery, customer support and fraud prevention. We do not collect or process online payment details. Payment is Lipa na M-Pesa on delivery or pickup after stock and delivery fees are confirmed.", order=1)
        self._section(pages["terms-and-conditions"], "text_image", "Terms & Conditions", body="Orders are requests until Gold Rogers confirms stock and delivery fees on WhatsApp. Payment is Lipa na M-Pesa on delivery or pickup. No online payment is accepted. Delivery fees are confirmed before payment. Pickup is available in Kakuma. Product specifications and warranty terms are confirmed in writing.", order=1)
        self._section(pages["services"], "services", "Our services", order=1)

    def _seed_menus(self, pages):
        sidebar = [
            ("MAIN", "Home", "bi-house", "page", "/"),
            ("MAIN", "Services", "bi-grid", "url", "/services/"),
            ("MAIN", "Get a Quote", "bi-chat-square-text", "url", "/services/quote/"),
            ("SHOP", "Shop", "bi-bag", "url", "/shop/"),
            ("SHOP", "Cart", "bi-cart3", "url", "/cart/"),
            ("SHOP", "Order / Checkout", "bi-truck", "url", "/checkout/"),
            ("COMPANY", "About", "bi-info-circle", "page", ""),
            ("COMPANY", "Contact", "bi-telephone", "page", ""),
            ("COMPANY", "WhatsApp", "bi-whatsapp", "whatsapp", ""),
        ]
        for order, (group, label, icon, link_type, url) in enumerate(sidebar):
            page = pages.get(label.lower()) if link_type == "page" else None
            MenuItem.objects.update_or_create(menu="sidebar", label=label, defaults={"group_label": group, "icon": icon, "link_type": link_type, "custom_url": url, "page": page, "badge": "cart" if label == "Cart" else "none", "order": order, "is_visible": True})
        for order, (label, slug) in enumerate((("About", "about"), ("Contact", "contact"), ("Privacy Policy", "privacy-policy"), ("Terms & Conditions", "terms-and-conditions"))):
            MenuItem.objects.update_or_create(menu="footer", label=label, defaults={"icon": "", "link_type": "page", "page": pages[slug], "order": order, "is_visible": True})

    def _seed_faqs(self):
        faqs = [
            ("How do I order?", "Add physical products to your cart and submit a delivery request. We confirm stock and the delivery fee on WhatsApp. Digital products have their own checkout instructions."),
            ("Can I pay online?", "No. Payment is Lipa na M-Pesa on delivery or pickup after confirmation."),
            ("Where can I pick up?", "Pickup is available in Kakuma. Delivery fees are confirmed before payment."),
            ("Are warranties provided?", "Warranty terms are confirmed in writing for each product."),
        ]
        for order, (question, answer) in enumerate(faqs):
            FAQItem.objects.update_or_create(question=question, defaults={"answer": answer, "order": order, "active": True})

    def _seed_areas(self):
        for order, name in enumerate(("Pickup in Kakuma", "Kakuma Town", "Kalobeyei", "Lodwar", "Other")):
            DeliveryArea.objects.get_or_create(name=name, defaults={"sort_order": order})

    def _seed_emails(self):
        EmailTemplate.objects.update_or_create(key="order_owner", defaults={"subject": "New order {{ order.reference }}", "body": "Customer: {{ order.full_name }}\nPhone: {{ order.phone }}\nSubtotal: {{ order.subtotal }}", "active": True})
        EmailTemplate.objects.update_or_create(key="order_customer", defaults={"subject": "Request received: {{ order.reference }}", "body": "We received your request. Stock and delivery fees will be confirmed on WhatsApp before payment.", "active": True})
        EmailTemplate.objects.update_or_create(key="quote_owner", defaults={"subject": "New Gold Rogers quote request", "body": "Name: {{ quote.name }}\nPhone: {{ quote.phone }}\nService: {{ quote.service }}\nMessage: {{ quote.message }}", "active": True})

    def _seed_groups(self):
        editor, _ = Group.objects.get_or_create(name="Content Editor")
        manager, _ = Group.objects.get_or_create(name="Shop Manager")
        content_permissions = Permission.objects.filter(
            content_type__app_label__in=("cms", "shop"),
            content_type__model__in=("page", "section", "card", "mediaasset", "menuitem", "category", "product"),
        )
        editor.permissions.set(content_permissions)
        shop_permissions = Permission.objects.filter(
            models.Q(content_type__app_label="shop", content_type__model__in=("product", "productimage"))
            | models.Q(content_type__app_label="orders", content_type__model__in=("order", "orderitem"))
        )
        manager.permissions.set(shop_permissions)
