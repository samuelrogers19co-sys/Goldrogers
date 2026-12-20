import re
from urllib.parse import parse_qs, urlsplit

from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from apps.cms.models import BackgroundMixin, MediaAsset
from .storage import DigitalProductStorage


def validate_upload(image):
    if image.size > 5 * 1024 * 1024:
        raise ValidationError("Image files must be smaller than 5 MB.")
    if getattr(image, "content_type", "") not in ("image/jpeg", "image/png", "image/webp"):
        raise ValidationError("Upload a JPG, PNG or WebP image.")


class Category(BackgroundMixin):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="categories/", blank=True, validators=[validate_upload])
    image_asset = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="shop_categories", limit_choices_to={"kind": "image"}, help_text="Optional media-library image for this category.")
    icon = models.CharField(max_length=60, blank=True, help_text="Optional Bootstrap Icons name.")
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("shop:category", args=[self.slug])


class Product(BackgroundMixin):
    CART_LISTING_TYPES = ("physical", "digital_paid", "digital_free")
    LISTING_TYPES = [
        ("physical", "Physical gadget"),
        ("digital_paid", "Digital product — paid"),
        ("digital_free", "Digital product — free"),
        ("linked_download", "Linked download"),
        ("affiliate_item", "Affiliate item"),
    ]
    SOURCES = [("gold_rogers", "Gold Rogers"), ("partner", "Partner")]
    PLATFORMS = [
        ("windows", "Windows"), ("mac", "Mac"), ("android", "Android"),
        ("excel", "Excel"), ("google_sheets", "Google Sheets"),
        ("notion", "Notion"), ("web", "Web"),
    ]
    LICENSES = [
        ("personal", "Personal"), ("team", "Team"), ("free", "Free"),
    ]
    PROMOTION_BADGES = [
        ("new", "New"), ("top_rated", "Top Rated"),
        ("best_seller", "Best Seller"),
    ]

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    listing_type = models.CharField(
        max_length=20,
        choices=LISTING_TYPES,
        default="physical",
        db_index=True,
        help_text="Keep new digital listings inactive until payment and download delivery are configured.",
    )
    source = models.CharField(max_length=12, choices=SOURCES, default="gold_rogers")
    short_spec = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    specs = models.JSONField(default=dict, blank=True)
    price = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        validators=[MinValueValidator(0)],
        help_text="Use 0 for free products and partner listings without a displayed price.",
    )
    old_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    stock = models.PositiveIntegerField(default=0)
    in_stock = models.BooleanField(default=True)
    active = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)
    warranty = models.CharField(max_length=180, default="Warranty confirmed on WhatsApp")
    image = models.ImageField(upload_to="products/", blank=True, validators=[validate_upload])
    image_asset = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="shop_products", limit_choices_to={"kind": "image"}, help_text="Optional media-library product image.")
    digital_file = models.FileField(
        upload_to="digital-products/",
        storage=DigitalProductStorage(),
        blank=True,
        help_text="Stored privately; do not link this file directly from public pages.",
    )
    platforms = models.JSONField(default=list, blank=True)
    license_type = models.CharField(max_length=12, choices=LICENSES, blank=True)
    version = models.CharField(max_length=60, blank=True)
    file_size = models.CharField(max_length=60, blank=True, help_text="Customer-facing size, for example 4 MB.")
    last_updated = models.DateField(null=True, blank=True)
    what_is_included = models.TextField(blank=True)
    file_formats = models.CharField(max_length=180, blank=True, help_text="For example .xlsx or .zip.")
    compatibility = models.TextField(blank=True)
    external_url = models.URLField(blank=True, help_text="Use HTTPS for linked downloads and partner listings.")
    button_text = models.CharField(max_length=60, blank=True, help_text="For example Download Now or Buy on Jumia.")
    affiliate_disclosure = models.CharField(
        max_length=180,
        default="We may earn a commission if you buy through this link.",
    )
    promotion_badge = models.CharField(max_length=16, choices=PROMOTION_BADGES, blank=True)
    demo_video_url = models.URLField(blank=True, help_text="YouTube URL; embedded without autoplay.")
    refund_policy_url = models.URLField(blank=True, help_text="Optional link to the digital refund/licence policy.")
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]

    def __str__(self):
        return self.name

    @property
    def is_digital(self):
        return self.listing_type in {"digital_paid", "digital_free"}

    @property
    def is_external(self):
        return self.listing_type in {"linked_download", "affiliate_item"}

    @property
    def is_partner_listing(self):
        return self.listing_type == "affiliate_item" or (
            self.listing_type == "linked_download" and self.source == "partner"
        )

    @property
    def platform_labels(self):
        labels = dict(self.PLATFORMS)
        if not isinstance(self.platforms, list):
            return []
        return [labels[value] for value in self.platforms if value in labels]

    @property
    def demo_video_embed_url(self):
        if not self.demo_video_url:
            return ""
        try:
            parsed = urlsplit(self.demo_video_url)
        except ValueError:
            return ""
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or parsed.hostname not in {
                "youtube.com", "www.youtube.com", "youtu.be", "www.youtube-nocookie.com",
            }
        ):
            return ""
        video_id = ""
        if parsed.hostname == "youtu.be":
            video_id = parsed.path.strip("/").split("/")[0]
        elif parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        else:
            parts = parsed.path.strip("/").split("/")
            if len(parts) == 2 and parts[0] in {"embed", "shorts", "live"}:
                video_id = parts[1]
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            return ""
        return f"https://www.youtube-nocookie.com/embed/{video_id}"

    def get_absolute_url(self):
        return reverse("shop:product", args=[self.slug])

    def clean(self):
        super().clean()
        errors = {}
        price = self.price
        if self.listing_type in {"physical", "digital_paid"} and price is not None and price <= 0:
            errors["price"] = "Enter a price greater than zero for this listing type."
        if self.listing_type == "digital_free" and price is not None and price != 0:
            errors["price"] = "Free digital products must have a price of 0."
        if self.listing_type in {"digital_paid", "digital_free"}:
            if self.source != "gold_rogers":
                errors["source"] = "Gold Rogers digital products must use the Gold Rogers source."
            if not self.license_type:
                errors["license_type"] = "Choose the licence shown to customers."
            if self.active and not self.digital_file:
                errors["digital_file"] = "Add the private download file before publishing."
            if self.active:
                required_digital_details = {
                    "what_is_included": "Describe what customers receive.",
                    "file_formats": "List the download file formats.",
                    "compatibility": "Describe compatible software or devices.",
                    "platforms": "Choose at least one supported platform.",
                    "version": "Enter the version or edition.",
                    "file_size": "Enter the customer-facing file size.",
                    "last_updated": "Enter the date this download was last updated.",
                }
                for field, message in required_digital_details.items():
                    if not getattr(self, field):
                        errors[field] = message
        if self.listing_type == "physical" and self.source != "gold_rogers":
            errors["source"] = "Physical products stocked by Gold Rogers must use the Gold Rogers source."
        if self.listing_type == "affiliate_item" and self.source != "partner":
            errors["source"] = "Affiliate items must use the Partner source."
        if self.listing_type == "affiliate_item" and not self.affiliate_disclosure:
            errors["affiliate_disclosure"] = "Add the affiliate disclosure shown to customers."
        if self.is_partner_listing and self.promotion_badge:
            errors["promotion_badge"] = "Partner listings must use the Partner Link badge."
        if self.listing_type in {"linked_download", "affiliate_item"}:
            if not self.external_url:
                errors["external_url"] = "Enter the HTTPS destination for this listing."
            else:
                try:
                    external_parts = urlsplit(self.external_url)
                except ValueError:
                    errors["external_url"] = "Enter a valid HTTPS destination."
                else:
                    if (
                        external_parts.scheme != "https"
                        or not external_parts.hostname
                        or external_parts.username
                        or external_parts.password
                    ):
                        errors["external_url"] = "External listing URLs must use HTTPS and cannot contain credentials."
            if not self.button_text:
                errors["button_text"] = "Set the button text for this external listing."
        if self.platforms and (
            not isinstance(self.platforms, list)
            or any(value not in dict(self.PLATFORMS) for value in self.platforms)
        ):
            errors["platforms"] = "Choose supported platforms from the list."
        if self.demo_video_url and not self.demo_video_embed_url:
            errors["demo_video_url"] = "Enter a valid HTTPS YouTube video URL."
        if errors:
            raise ValidationError(errors)

    @property
    def discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return round((self.old_price - self.price) / self.old_price * 100)
        return 0

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/gallery/", validators=[validate_upload])
    alt = models.CharField(max_length=180, blank=True)
    order = models.PositiveIntegerField(default=0)

# Create your models here.
