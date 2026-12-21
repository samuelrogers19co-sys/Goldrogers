import re
import shutil
import subprocess
import tempfile
import warnings
from pathlib import Path
from io import BytesIO

from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.urls import reverse
from PIL import Image, ImageOps


def validate_media_file(upload):
    ext = Path(upload.name).suffix.lower()
    if ext in {".mp4", ".webm"}:
        limit = getattr(settings, "CMS_MAX_VIDEO_MB", 25)
        settings_row = SiteSettings.objects.order_by().values("max_video_mb").first()
        if settings_row:
            limit = settings_row["max_video_mb"]
    else:
        limit = getattr(settings, "CMS_MAX_IMAGE_MB", 8)
        settings_row = SiteSettings.objects.order_by().values("max_image_mb").first()
        if settings_row:
            limit = settings_row["max_image_mb"]
    if upload.size > limit * 1024 * 1024:
        raise ValidationError("This file is larger than the configured media upload limit.")
    if ext not in {".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif", ".mp4", ".webm"}:
        raise ValidationError("Use a JPG, PNG, WebP, SVG, GIF, MP4 or WebM file.")


class MediaAsset(models.Model):
    IMAGE = "image"
    VIDEO = "video"
    KIND_CHOICES = [(IMAGE, "Image"), (VIDEO, "Video")]

    title = models.CharField(max_length=180, help_text="A friendly name to find this file in the media library.")
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, help_text="Choose Image or Video.")
    file = models.FileField(upload_to="library/%Y/%m/", validators=[validate_media_file], help_text="Upload an image or video within the limits in Site Settings.")
    poster = models.ForeignKey("self", on_delete=models.SET_NULL, null=True, blank=True, related_name="video_posters", help_text="Choose a still image used while a video is paused.")
    alt_text = models.CharField(max_length=220, blank=True, help_text="Describe this image for customers using screen readers.")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    variants = models.JSONField(default=dict, blank=True, editable=False)

    class Meta:
        ordering = ["-uploaded_at"]
        verbose_name = "Media library item"
        verbose_name_plural = "Media library"

    def __str__(self):
        return self.title

    @property
    def srcset(self):
        from django.core.files.storage import default_storage

        return ", ".join(
            f"{default_storage.url(path)} {width}w"
            for width, path in sorted((self.variants or {}).items(), key=lambda item: int(item[0]))
        )

    def clean(self):
        super().clean()
        ext = Path(self.file.name).suffix.lower() if self.file else ""
        if self.file and self.kind == self.VIDEO and ext not in {".mp4", ".webm"}:
            raise ValidationError({"file": "Choose an MP4 or WebM video file."})
        if self.file and self.kind == self.IMAGE and ext not in {".jpg", ".jpeg", ".png", ".webp", ".svg", ".gif"}:
            raise ValidationError({"file": "Choose an image file."})
        if self.kind == self.VIDEO and not self.poster_id and not shutil.which("ffmpeg"):
            raise ValidationError({"poster": "Add a poster image for every video."})
        if self.poster_id and self.poster.kind != self.IMAGE:
            raise ValidationError({"poster": "Choose an image for the video poster."})
        if self.file:
            try:
                self.file.open("rb")
                header = self.file.read(512)
                self.file.seek(0)
                if self.kind == self.VIDEO:
                    valid_video = (ext == ".mp4" and b"ftyp" in header[:32]) or (ext == ".webm" and header.startswith(bytes.fromhex("1A45DFA3")))
                    if not valid_video:
                        raise ValidationError({"file": "The file contents do not match an MP4 or WebM video."})
                elif ext == ".svg":
                    if b"<svg" not in header.lower():
                        raise ValidationError({"file": "The file contents do not look like an SVG image."})
                else:
                    image = Image.open(self.file)
                    image.verify()
            except ValidationError:
                raise
            except (OSError, ValueError):
                raise ValidationError({"file": "The uploaded file contents are not a valid image."})

    def save(self, *args, **kwargs):
        if self.kind == self.VIDEO and not self.poster_id:
            self._generate_video_poster()
        if self.file and self.kind == self.IMAGE and Path(self.file.name).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
            try:
                self.file.open("rb")
                source_image = ImageOps.exif_transpose(Image.open(self.file))
                image = source_image.convert("RGBA" if "A" in source_image.getbands() else "RGB")
                variants = {}
                from django.core.files.storage import default_storage
                for width in (480, 960, 1600):
                    resized = image.copy()
                    resized.thumbnail((width, width * 2))
                    buffer = BytesIO()
                    resized.save(buffer, "WEBP", quality=82)
                    key = f"library/variants/{Path(self.file.name).stem}-{width}.webp"
                    if not default_storage.exists(key):
                        default_storage.save(key, ContentFile(buffer.getvalue()))
                    variants[str(width)] = key
                buffer = BytesIO()
                image.save(buffer, "WEBP", quality=84)
                self.file.save(f"{Path(self.file.name).stem}.webp", ContentFile(buffer.getvalue()), save=False)
                self.variants = variants
            except (OSError, ValueError):
                raise ValidationError({"file": "This image could not be read. Please upload a valid image file."})
        super().save(*args, **kwargs)

    def _generate_video_poster(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise ValidationError({"poster": "Upload a poster image; ffmpeg is not installed on this server."})
        with tempfile.TemporaryDirectory() as temp_dir:
            video_path = Path(temp_dir, "source-video")
            poster_path = Path(temp_dir, "poster.jpg")
            self.file.open("rb")
            with video_path.open("wb") as destination:
                shutil.copyfileobj(self.file, destination)
            result = subprocess.run(
                [
                    ffmpeg, "-loglevel", "error", "-i", str(video_path),
                    "-frames:v", "1", "-vf", "scale=960:-1", "-y", str(poster_path),
                ],
                capture_output=True,
                check=False,
                timeout=20,
            )
            if result.returncode or not poster_path.is_file():
                details = result.stderr.decode("utf-8", errors="replace")[-300:]
                raise ValidationError({"poster": f"Could not generate a video poster: {details}"})
            with poster_path.open("rb") as poster_file:
                self.poster = MediaAsset.objects.create(
                    title=f"{self.title} poster",
                    kind=self.IMAGE,
                    file=ContentFile(poster_file.read(), name=f"{Path(self.title).stem or 'video'}-poster.jpg"),
                    alt_text=f"Poster for {self.title}",
                )

    @property
    def in_use(self):
        return [
            str(page) for page in Page.objects.filter(
                models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self) | models.Q(share_image=self)
            )
        ] + [
            str(section) for section in Section.objects.filter(
                models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self)
            )
        ] + [
            str(card) for card in Card.objects.filter(
                models.Q(image=self) | models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self)
            )
        ] + [
            str(settings) for settings in SiteSettings.objects.filter(
                models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self)
                | models.Q(logo_full=self) | models.Q(logo_light=self) | models.Q(logo_dark=self)
                | models.Q(logo_monogram=self) | models.Q(favicon=self) | models.Q(default_share_image=self)
            )
        ] + [
            str(category) for category in apps.get_model("shop", "Category").objects.filter(
                models.Q(image_asset=self) | models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self)
            )
        ] + [
            str(product) for product in apps.get_model("shop", "Product").objects.filter(
                models.Q(image_asset=self) | models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self)
            )
        ] + [
            str(service) for service in apps.get_model("services", "Service").objects.filter(
                models.Q(image_asset=self) | models.Q(bg_image=self) | models.Q(bg_image_mobile=self) | models.Q(bg_video=self)
            )
        ]


class BackgroundMixin(models.Model):
    BG_CHOICES = [
        ("none", "None"),
        ("solid", "Solid colour"),
        ("gradient", "Gradient"),
        ("image", "Image"),
        ("video", "Video"),
    ]
    POSITION_CHOICES = [(v, v.title()) for v in ("center", "top", "bottom", "left", "right")]
    SIZE_CHOICES = [("cover", "Cover"), ("contain", "Contain")]
    bg_type = models.CharField(max_length=12, choices=BG_CHOICES, default="none", help_text="Choose how this section or element is filled.")
    bg_color = models.CharField(max_length=7, blank=True, default="", help_text="A solid background colour in #RRGGBB format.")
    gradient_from = models.CharField(max_length=7, blank=True, default="", help_text="Starting colour for a gradient.")
    gradient_to = models.CharField(max_length=7, blank=True, default="", help_text="Ending colour for a gradient.")
    gradient_angle = models.PositiveSmallIntegerField(default=135, validators=[MaxValueValidator(360)], help_text="Gradient direction in degrees.")
    bg_image = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="%(app_label)s_%(class)s_bg_image", limit_choices_to={"kind": "image"}, help_text="Select an image from the media library.")
    bg_image_mobile = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="%(app_label)s_%(class)s_mobile_bg", limit_choices_to={"kind": "image"}, help_text="Optional image used on phones.")
    bg_video = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="%(app_label)s_%(class)s_bg_video", limit_choices_to={"kind": "video"}, help_text="Videos are skipped on phones unless enabled.")
    video_on_mobile = models.BooleanField(default=False, help_text="Allow video playback on phones when data saving is off.")
    bg_position = models.CharField(max_length=10, choices=POSITION_CHOICES, default="center", help_text="Choose where the background image is anchored.")
    bg_size = models.CharField(max_length=10, choices=SIZE_CHOICES, default="cover", help_text="Choose how the background image fits.")
    parallax = models.BooleanField(default=False, help_text="Add subtle scroll movement on devices without touch.")
    overlay_color = models.CharField(max_length=7, default="#081428", help_text="Overlay colour used to keep text readable.")
    overlay_opacity = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(90)], help_text="Overlay strength from 0 to 90 percent.")
    blur_px = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(20)], help_text="Background-media blur from 0 to 20 pixels.")
    glass = models.BooleanField(default=False, help_text="Frost this panel with a glass effect.")
    glass_opacity = models.PositiveSmallIntegerField(default=8, validators=[MaxValueValidator(100)], help_text="Glass fill strength as a percentage.")
    glass_blur = models.PositiveSmallIntegerField(default=16, validators=[MaxValueValidator(30)], help_text="Glass blur from 0 to 30 pixels.")

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        for field in ("bg_color", "gradient_from", "gradient_to", "overlay_color"):
            value = getattr(self, field, "")
            if value and not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                raise ValidationError({field: "Enter a valid colour such as #081428."})
        if self.bg_type == "image" and not self.bg_image_id:
            raise ValidationError({"bg_image": "Select an image or choose another background type."})
        if self.bg_type == "video" and not self.bg_video_id:
            raise ValidationError({"bg_video": "Select a video or choose another background type."})


class Palette(models.Model):
    name = models.CharField(max_length=80, help_text="Name this light or dark colour palette.")
    primary = models.CharField(max_length=7, default="#F2B91F", help_text="Main highlight and button colour.")
    secondary = models.CharField(max_length=7, default="#A9D8F0", help_text="Secondary accent colour.")
    background = models.CharField(max_length=7, default="#081428", help_text="Page background colour.")
    surface = models.CharField(max_length=7, default="#0B1B38", help_text="Card and panel surface colour.")
    text = models.CharField(max_length=7, default="#E8EEF8", help_text="Main text colour.")
    muted_text = models.CharField(max_length=7, default="#9FB0C8", help_text="Muted and secondary text colour.")
    border = models.CharField(max_length=7, default="#FFFFFF", help_text="Border colour; transparency is applied automatically.")
    link = models.CharField(max_length=7, default="#A9D8F0", help_text="Link colour.")
    success = models.CharField(max_length=7, default="#58D68D", help_text="Success state colour.")
    warning = models.CharField(max_length=7, default="#F2B91F", help_text="Warning state colour.")
    danger = models.CharField(max_length=7, default="#FF7A7A", help_text="Error and danger colour.")
    button_text_color_on_primary = models.CharField(max_length=7, default="#081428", help_text="Text colour on primary buttons.")

    class Meta:
        verbose_name = "Theme palette"

    def __str__(self):
        return self.name

    def clean(self):
        for field in ("primary", "secondary", "background", "surface", "text", "muted_text", "border", "link", "success", "warning", "danger", "button_text_color_on_primary"):
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", getattr(self, field)):
                raise ValidationError({field: "Enter a six-digit hex colour, for example #081428."})


class Theme(BackgroundMixin):
    SHADOWS = [("none", "None"), ("soft", "Soft"), ("medium", "Medium"), ("strong", "Strong")]
    FONTS = [(v, v) for v in ("Poppins", "Inter", "Montserrat", "Playfair Display", "Roboto", "Lato", "Nunito", "Space Grotesk")]
    BUTTONS = [(v, v.title()) for v in ("solid", "outline", "pill", "glass")]
    ANIMATIONS = [(v, v.title()) for v in ("none", "subtle", "lively")]
    name = models.CharField(max_length=100, help_text="A name shown in the theme list.")
    is_active = models.BooleanField(default=False, help_text="Only one theme can be active at a time.")
    dark_palette = models.ForeignKey(Palette, on_delete=models.PROTECT, related_name="dark_themes", help_text="Colours used when Night mode is selected.")
    light_palette = models.ForeignKey(Palette, on_delete=models.PROTECT, related_name="light_themes", help_text="Colours used when Light mode is selected.")
    radius_px = models.PositiveSmallIntegerField(default=16, validators=[MaxValueValidator(32)], help_text="Corner roundness from 0 to 32 pixels.")
    glass_default_opacity = models.PositiveSmallIntegerField(default=8, validators=[MaxValueValidator(100)], help_text="Default glass fill strength.")
    glass_default_blur = models.PositiveSmallIntegerField(default=16, validators=[MaxValueValidator(30)], help_text="Default glass blur in pixels.")
    shadow_strength = models.CharField(max_length=10, choices=SHADOWS, default="soft", help_text="Default card shadow.")
    heading_font = models.CharField(max_length=30, choices=FONTS, default="Poppins", help_text="Choose a locally hosted heading font.")
    body_font = models.CharField(max_length=30, choices=FONTS, default="Inter", help_text="Choose a locally hosted body font.")
    base_font_size = models.PositiveSmallIntegerField(default=16, validators=[MinValueValidator(15), MaxValueValidator(18)], help_text="Base text size from 15 to 18 pixels.")
    button_style = models.CharField(max_length=10, choices=BUTTONS, default="solid", help_text="Default button appearance.")
    animation_level = models.CharField(max_length=10, choices=ANIMATIONS, default="subtle", help_text="Control decorative animation.")
    sidebar_tint = models.CharField(max_length=7, default="#0B1B38", help_text="Sidebar tint colour.")
    sidebar_opacity = models.PositiveSmallIntegerField(default=82, validators=[MaxValueValidator(100)], help_text="Sidebar background strength.")
    sidebar_blur = models.PositiveSmallIntegerField(default=16, validators=[MaxValueValidator(30)], help_text="Sidebar blur in pixels.")
    sidebar_glow_color = models.CharField(max_length=7, default="#F2B91F", help_text="Glow colour at the bottom of the sidebar.")
    sidebar_active_pill_color = models.CharField(max_length=7, default="#FFFFFF", help_text="Highlight colour behind the active menu item.")
    sidebar_width_expanded = models.PositiveSmallIntegerField(default=270, validators=[MinValueValidator(220), MaxValueValidator(340)], help_text="Expanded sidebar width in pixels.")
    sidebar_width_collapsed = models.PositiveSmallIntegerField(default=72, validators=[MinValueValidator(56), MaxValueValidator(100)], help_text="Collapsed sidebar width in pixels.")
    custom_css = models.TextField(blank=True, help_text="Advanced: custom CSS, editable by superusers only. Incorrect CSS can affect the whole site.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        for field in ("sidebar_tint", "sidebar_glow_color", "sidebar_active_pill_color"):
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", getattr(self, field)):
                raise ValidationError({field: "Enter a valid six-digit hex colour."})
        for mode, palette in (("dark", self.dark_palette), ("light", self.light_palette)):
            if palette is None:
                continue
            checks = [
                (palette.text, palette.background, "text on background"),
                (palette.button_text_color_on_primary, palette.primary, "primary-button text"),
                (palette.link, palette.background, "link on background"),
            ]
            for foreground, background, label in checks:
                contrast = contrast_ratio(foreground, background)
                if contrast < 3:
                    raise ValidationError(f"{mode.title()} palette: {label} contrast is {contrast:.2f}:1; it must be at least 3:1.")
                if contrast < 4.5:
                    warnings.warn(f"{mode.title()} palette {label} contrast is {contrast:.2f}:1, below the recommended 4.5:1.", UserWarning)

    def save(self, *args, **kwargs):
        if self.is_active:
            Theme.objects.exclude(pk=self.pk).update(is_active=False)
        super().save(*args, **kwargs)
        from django.core.cache import cache
        cache.delete("cms_active_theme")

    def activate(self):
        with transaction.atomic():
            Theme.objects.exclude(pk=self.pk).update(is_active=False)
            Theme.objects.filter(pk=self.pk).update(is_active=True)
            self.is_active = True
        from django.core.cache import cache
        cache.delete("cms_active_theme")


def _luminance(hex_color):
    values = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
    return .2126 * linear[0] + .7152 * linear[1] + .0722 * linear[2]


def contrast_ratio(first, second):
    light, dark = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (light + .05) / (dark + .05)


class SiteSettings(BackgroundMixin):
    brand_name = models.CharField(max_length=120, default="Gold Rogers", help_text="Business name shown around the website.")
    tagline = models.CharField(max_length=180, default="Digital Solutions & Quality Tech Products", help_text="Short description shown in the header and search previews.")
    logo_full = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="settings_full_logos", help_text="Upload the full logo.")
    logo_light = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="settings_light_logos", help_text="Optional logo for dark backgrounds.")
    logo_dark = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="settings_dark_logos", help_text="Optional logo for light backgrounds.")
    logo_monogram = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="settings_monograms", help_text="Square logo mark for the sidebar.")
    favicon = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="settings_favicons", help_text="Small browser-tab icon.")
    home_page = models.ForeignKey("Page", on_delete=models.SET_NULL, null=True, blank=True, related_name="homepage_settings", help_text="Choose the page used for the homepage.")
    phone = models.CharField(max_length=40, default="+254708207599", help_text="Public contact phone.")
    whatsapp_number = models.CharField(max_length=40, default="254708207599", help_text="WhatsApp number with country code, without spaces.")
    email = models.EmailField(default="mtangerodger@gmail.com", help_text="Public contact email.")
    address = models.CharField(max_length=180, default="Kakuma, Kenya", help_text="Public business address.")
    maps_link = models.URLField(blank=True, help_text="Google Maps link, if available.")
    opening_hours = models.CharField(max_length=180, default="We open at 8:30 am, Nairobi time.", help_text="Opening hours text shown to customers.")
    facebook = models.URLField(blank=True, help_text="Optional Facebook page.")
    instagram = models.URLField(blank=True, help_text="Optional Instagram profile.")
    x_url = models.URLField(blank=True, help_text="Optional X profile.")
    tiktok = models.URLField(blank=True, help_text="Optional TikTok profile.")
    youtube = models.URLField(blank=True, help_text="Optional YouTube channel.")
    linkedin = models.URLField(blank=True, help_text="Optional LinkedIn page.")
    footer_text = models.TextField(default="Digital Solutions & Quality Tech Products", help_text="Text displayed in the footer.")
    copyright_text = models.CharField(max_length=180, default="© Gold Rogers", help_text="Copyright line in the footer.")
    announcement_enabled = models.BooleanField(default=False, help_text="Show an announcement at the top of the site.")
    announcement_text = models.CharField(max_length=240, blank=True, help_text="Announcement message.")
    announcement_link = models.URLField(blank=True, help_text="Optional link for the announcement.")
    announcement_bg = models.CharField(max_length=7, default="#F2B91F", help_text="Announcement background colour.")
    announcement_text_color = models.CharField(max_length=7, default="#081428", help_text="Announcement text colour.")
    announcement_start = models.DateTimeField(null=True, blank=True, help_text="Optional time the announcement starts.")
    announcement_end = models.DateTimeField(null=True, blank=True, help_text="Optional time the announcement ends.")
    currency_symbol = models.CharField(max_length=12, default="KES", help_text="Currency label shown before prices.")
    cookie_notice = models.CharField(max_length=320, default="This site uses essential cookies to remember your cart.", help_text="Short cookie notice.")
    default_seo_title = models.CharField(max_length=180, default="Gold Rogers | Digital Solutions & Quality Tech Products", help_text="Default search and browser title.")
    default_seo_description = models.CharField(max_length=300, default="Digital services and quality tech products in Kakuma, Kenya.", help_text="Default search result description.")
    default_share_image = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="settings_share_images", help_text="Default social-share image.")
    max_image_mb = models.PositiveSmallIntegerField(default=8, validators=[MinValueValidator(1), MaxValueValidator(50)], help_text="Maximum image upload size.")
    max_video_mb = models.PositiveSmallIntegerField(default=25, validators=[MinValueValidator(1), MaxValueValidator(100)], help_text="Maximum video upload size.")
    whatsapp_default_message = models.CharField(max_length=240, default="Hello Gold Rogers", help_text="Default WhatsApp greeting.")
    order_email_recipients = models.CharField(max_length=400, blank=True, help_text="Comma-separated addresses for order notifications.")
    auto_categories_in_shop_menu = models.BooleanField(default=True, help_text="Automatically add active product categories under the Shop menu item.")
    labels = models.JSONField(default=dict, blank=True, help_text="Optional wording overrides for common buttons and empty states.")
    maintenance_mode = models.BooleanField(default=False, help_text="Temporarily show the maintenance message to visitors.")
    maintenance_message = models.CharField(max_length=240, default="We are making a few improvements. Please check back soon.", help_text="Message shown during maintenance.")

    class Meta:
        verbose_name = "Site Settings"

    def __str__(self):
        return "Site Settings"

    def save(self, *args, **kwargs):
        kwargs.pop("force_insert", None)
        self.pk = 1
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        for field in ("announcement_bg", "announcement_text_color"):
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", getattr(self, field)):
                raise ValidationError({field: "Enter a valid six-digit hex colour."})

    @classmethod
    def load(cls):
        return cls.objects.first() or cls()

    def get_labels(self):
        defaults = {
            "shop_gadgets": "Shop Products", "get_quote": "Get a Free Quote", "add_to_cart": "Add to cart",
            "order_whatsapp": "Order on WhatsApp", "request_delivery": "Request Delivery",
            "learn_more": "Learn more", "no_products": "No products are listed yet.",
            "open_map": "Open map", "latest_gadgets": "Latest products",
            "contact": "Contact", "footer_navigation": "Footer navigation",
            "search_gadgets": "Search products...", "main_menu": "MAIN", "shop_menu": "SHOP",
            "company_menu": "COMPANY", "home": "Home", "services": "Services",
            "request_quote": "Get a Quote", "shop": "Shop", "cart": "Cart",
            "delivery": "Order / Checkout", "about": "About", "whatsapp": "WhatsApp",
            "night_mode": "Night mode", "open_now": "Open now", "menu": "Open navigation",
            "expand_sidebar": "Expand sidebar", "toggle_sidebar": "Toggle sidebar",
            "toggle_theme": "Toggle theme", "order_on_whatsapp": "Order on WhatsApp",
            "account_options": "Account options", "call": "Call", "email": "Email",
            "notification": "New notification",
            "breadcrumb": "Breadcrumb", "in_stock": "In stock", "out_of_stock": "Out of stock",
            "quantity": "Quantity", "description": "Description", "specifications": "Specifications",
            "warranty": "Warranty", "related_products": "Related products", "gadget": "Gadget",
            "phone_search": "Search", "previous": "Previous", "next": "Next",
            "skip_to_content": "Skip to content", "open_navigation": "Open navigation",
            "home_title": "Home", "shop_title": "Shop Products", "shop_eyebrow": "Gold Rogers Shop",
            "shop_heading": "Digital & Physical Products", "search": "Search", "search_placeholder": "Search products...",
            "category": "Category", "all_categories": "All categories", "sort": "Sort",
            "newest": "Newest", "price_low_high": "Price low–high", "price_high_low": "Price high–low",
            "minimum_price": "Min", "maximum_price": "Max", "in_stock_only": "In stock only",
            "apply_filters": "Apply filters", "no_matching_products": "No products match these filters.",
            "page_of": "Page", "of": "of", "empty_cart": "Your cart is empty",
            "empty_cart_text": "Add products from the shop.", "update": "Update",
            "remove": "Remove", "subtotal": "Subtotal", "delivery_fee": "Delivery fee",
            "to_be_confirmed_whatsapp": "To be confirmed on WhatsApp",
            "checkout_title": "Request Delivery", "digital_checkout_title": "Digital checkout",
            "full_name": "Full name", "phone": "Phone",
            "email_optional": "Email (optional)", "email": "Email", "delivery_area": "Delivery area",
            "choose_area": "Choose area", "address_landmark": "Address / landmark",
            "preferred_date": "Preferred date", "preferred_time": "Preferred time", "notes": "Notes",
            "payment_confirmation": "I will pay with Lipa na M-Pesa on delivery or pickup.",
            "digital_payment_instructions": "Pay with M-Pesa using these details:",
            "mpesa_reference": "M-Pesa transaction code",
            "digital_payment_review": "We aim to verify payment within 2 hours. Download links are sent only after manual verification.",
            "digital_payment_unavailable": "Digital checkout is temporarily unavailable. Please contact Gold Rogers on WhatsApp.",
            "digital_file_unavailable": "A download for this digital product is unavailable right now. Please contact Gold Rogers.",
            "payment_reference_required": "Enter the M-Pesa transaction code for this payment.",
            "payment_reference_invalid": "The M-Pesa transaction code must be 80 characters or fewer.",
            "payment_reference_used": "That M-Pesa transaction code has already been submitted for another order.",
            "digital_email_required": "Enter an email address so we can send your order updates and download links.",
            "invalid_email": "Enter a valid email address.",
            "phone_required": "Enter a phone number for delivery or pickup coordination.",
            "name_required": "Enter your full name.",
            "delivery_area_required": "Choose an active delivery or pickup area.",
            "submit_digital_order": "Submit digital order",
            "submit_delivery_request": "Submit delivery request", "order_summary": "Order summary",
            "delivery_fee_status": "Delivery fee shows", "request_received": "Request received",
            "digital_payment_pending": "We received your order and M-Pesa transaction code. Payment is awaiting manual verification; we aim to review it within 2 hours. Download links will be emailed after verification.",
            "digital_payment_rejected": "We could not verify the M-Pesa payment. Contact Gold Rogers on WhatsApp with your order reference for help.",
            "free_download_email_sent": "Your free download link has been sent to your email address.",
            "confirm_on_whatsapp": "Confirm on WhatsApp", "delivery_request_received": "We received your delivery request. We will confirm stock and delivery fee on WhatsApp before you pay.",
            "quote_title": "Request a Quote", "name": "Name", "select_service": "Select a service",
            "budget_range": "Budget range", "budget_placeholder": "Example: KES 20,000–50,000",
            "project_message": "Project message", "send_quote_request": "Send quote request",
            "quote_received": "Quote request received", "quote_thanks": "Thank you",
            "quote_contact": "Gold Rogers will contact you on", "digital_service": "Digital service",
            "who_its_for": "Who it's for", "deliverables": "Deliverables", "packages": "Packages",
            "request_quote": "Request a Quote", "request_quote_package": "Request quote",
            "view_service": "View service", "services_title": "Services built for you",
            "services_eyebrow": "Digital Solutions", "services_empty": "No services are listed yet.",
            "about_title": "About", "contact_title": "Contact", "contact_intro": "Let's talk",
            "address": "Address", "opening": "Opening", "whatsapp_us": "WhatsApp us",
            "faq_title": "Frequently asked questions", "faq_empty": "No answers are available yet.",
            "legal_information": "Legal information", "privacy_policy": "Privacy Policy",
            "terms_conditions": "Terms & Conditions", "content_unavailable": "This information is not available yet.",
            "page_not_found": "Page not found", "page_not_found_help": "The page may have moved or the link may be incorrect.",
            "back_home": "Back to home", "server_error": "Something went wrong",
            "server_error_help": "Please try again or contact Gold Rogers on WhatsApp.",
            "whatsapp_gold_rogers": "WhatsApp Gold Rogers", "your_cart": "Your cart",
            "delivery_fee_label": "Delivery fee", "delivery_fee_to_confirm": "Delivery fee: To be confirmed on WhatsApp",
            "shop_now": "Shop Products", "view_shop": "View shop", "send_message": "Send",
            "phone_placeholder": "07xx xxx xxx", "project_quote_error": "Enter a valid Kenyan phone number.",
            "about_us": "About us", "our_location": "Our location",
            "contact_details": "Contact details", "map_title": "Business location map",
            "digital_solutions": "Digital Solutions", "title_separator": "|",
            "featured_categories": "Featured categories", "no_categories": "No categories are available yet.",
            "no_services": "No services are listed yet.", "view_shop": "View shop",
            "service": "Service", "pagination": "Pagination", "whatsapp_short": "WA",
            "invalid_phone": "Enter a valid Kenyan phone number.",
            "checkout_wait": "Please wait a few minutes before submitting another request.",
            "payment_confirmation_required": "Payment confirmation is required.",
            "show_shop_categories": "Show shop categories",
            "hide_shop_categories": "Hide shop categories",
            "digital_product": "Digital product",
            "free_download": "Free download",
            "partner_link": "Partner Link",
            "linked_download": "Linked download",
            "new_badge": "New",
            "top_rated_badge": "Top Rated",
            "best_seller_badge": "Best Seller",
            "free": "Free",
            "partner_price": "See price on partner site",
            "included_in_download": "What is included",
            "file_formats": "File formats",
            "compatibility": "Compatibility",
            "platform": "Platform",
            "version": "Version",
            "file_size": "File size",
            "last_updated": "Last updated",
            "license": "Licence",
            "demo_video": "Product demo",
            "refund_policy": "Licence and refund policy",
            "support_whatsapp": "Need help? Contact us on WhatsApp",
        }
        return {**defaults, **(self.labels or {})}


class Page(BackgroundMixin):
    TEMPLATE_CHOICES = [("standard", "Standard"), ("landing", "Landing"), ("legal", "Legal")]
    title = models.CharField(max_length=150, help_text="Page title shown to visitors.")
    slug = models.SlugField(unique=True, help_text="Short web address; use lowercase words and hyphens.")
    is_published = models.BooleanField(default=True, help_text="Published pages are visible to visitors.")
    show_in_menu = models.BooleanField(default=False, help_text="Allow this page to be added to menus.")
    seo_title = models.CharField(max_length=180, blank=True, help_text="Optional custom search title.")
    seo_description = models.CharField(max_length=300, blank=True, help_text="Optional search result description.")
    share_image = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="shared_pages", help_text="Optional social-share image.")
    template = models.CharField(max_length=12, choices=TEMPLATE_CHOICES, default="standard", help_text="Choose the page layout.")
    hero_heading = models.CharField(max_length=200, blank=True, help_text="Large heading at the top of this page.")
    hero_subheading = models.TextField(blank=True, help_text="Supporting text beneath the main heading.")
    button_one_label = models.CharField(max_length=80, blank=True, help_text="Optional first button label.")
    button_one_link = models.CharField(max_length=300, blank=True, help_text="Optional first button URL.")
    button_one_style = models.CharField(max_length=20, default="btn-gold", help_text="CSS style name for the first button.")
    button_two_label = models.CharField(max_length=80, blank=True, help_text="Optional second button label.")
    button_two_link = models.CharField(max_length=300, blank=True, help_text="Optional second button URL.")
    button_two_style = models.CharField(max_length=20, default="btn-glass", help_text="CSS style name for the second button.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first in admin lists.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        video_count = self.sections.filter(bg_type="video").count() if self.pk else 0
        if self.bg_type == "video":
            video_count += 1
        if video_count > 2:
            raise ValidationError("A page can use no more than two background videos, including its hero.")

    def get_absolute_url(self):
        if self.slug == "home":
            return reverse("core:home")
        return reverse("cms:page", kwargs={"slug": self.slug})


class Section(BackgroundMixin):
    TYPES = [
        ("text_image", "Text and image"), ("card_grid", "Card grid"), ("latest_products", "Latest products"),
        ("categories", "Featured categories"), ("services", "Services grid"), ("cta", "Call to action band"),
        ("gallery", "Image/video gallery"), ("faq", "FAQ accordion"), ("testimonials", "Testimonials"),
        ("steps", "Steps / how it works"), ("contact", "Contact block"), ("trust", "Trust bar"),
        ("map", "Embed map"), ("custom_html", "Custom HTML"),
    ]
    ALIGNMENTS = [(v, v.title()) for v in ("left", "center", "right")]
    PADDINGS = [(v, v.title()) for v in ("none", "small", "medium", "large")]
    SHOW_ON = [(v, v.replace("_", " ").title()) for v in ("all", "desktop_only", "mobile_only")]
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="sections", help_text="Page that contains this section.")
    section_type = models.CharField(max_length=20, choices=TYPES, help_text="Choose the kind of content to display.")
    eyebrow = models.CharField(max_length=120, blank=True, help_text="Small introductory label above the heading.")
    heading = models.CharField(max_length=200, blank=True, help_text="Section heading.")
    subheading = models.CharField(max_length=240, blank=True, help_text="Short supporting heading.")
    body = models.TextField(blank=True, help_text="Main text. Basic HTML is safely cleaned when displayed.")
    alignment = models.CharField(max_length=10, choices=ALIGNMENTS, default="left", help_text="Text alignment.")
    columns = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(6)], help_text="Number of columns on desktop.")
    padding_top = models.CharField(max_length=10, choices=PADDINGS, default="medium", help_text="Space above the section.")
    padding_bottom = models.CharField(max_length=10, choices=PADDINGS, default="medium", help_text="Space below the section.")
    text_mode = models.CharField(max_length=16, choices=[("auto", "Automatic contrast"), ("light", "Light text"), ("dark", "Dark text")], default="auto", help_text="Choose a readable text colour.")
    container_width = models.CharField(max_length=10, choices=[("narrow", "Narrow"), ("normal", "Normal"), ("full", "Full width")], default="normal", help_text="Content width.")
    anchor_id = models.SlugField(blank=True, help_text="Optional link target, such as services.")
    is_visible = models.BooleanField(default=True, help_text="Hide this section without deleting it.")
    show_on = models.CharField(max_length=15, choices=SHOW_ON, default="all", help_text="Choose which devices show the section.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first.")
    product_count = models.PositiveSmallIntegerField(default=8, validators=[MinValueValidator(1), MaxValueValidator(24)], help_text="Number of products to show.")
    category = models.ForeignKey("shop.Category", on_delete=models.SET_NULL, null=True, blank=True, help_text="Optional product category filter.")
    custom_html = models.TextField(blank=True, help_text="Advanced: superusers only. Unsafe HTML is removed.")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.heading or self.get_section_type_display()

    def clean(self):
        super().clean()
        if self.bg_type == "video" and self.page_id:
            video_count = self.page.sections.filter(bg_type="video").exclude(pk=self.pk).count()
            if self.page.bg_type == "video":
                video_count += 1
            if video_count >= 2:
                raise ValidationError({"bg_video": "A page can use no more than two background videos, including its hero."})


class Card(BackgroundMixin):
    HOVERS = [(v, v.replace("_", " ").title()) for v in ("none", "lift", "zoom_image", "glow", "accent_bar")]
    SIZES = [(v, v.title()) for v in ("normal", "wide", "tall")]
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name="cards", help_text="Section containing this card.")
    title = models.CharField(max_length=180, help_text="Card heading.")
    text = models.TextField(blank=True, help_text="Card description.")
    icon = models.CharField(max_length=60, blank=True, help_text="Optional Bootstrap Icons name, for example bi-globe.")
    image = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="content_cards", limit_choices_to={"kind": "image"}, help_text="Optional card image.")
    link_label = models.CharField(max_length=80, blank=True, help_text="Optional link or button label.")
    link_url = models.CharField(max_length=300, blank=True, help_text="Optional page path or full URL.")
    linked_page = models.ForeignKey(Page, on_delete=models.SET_NULL, null=True, blank=True, related_name="linked_cards", help_text="Or choose a page.")
    linked_category = models.ForeignKey("shop.Category", on_delete=models.SET_NULL, null=True, blank=True, help_text="Or choose a shop category.")
    linked_product = models.ForeignKey("shop.Product", on_delete=models.SET_NULL, null=True, blank=True, help_text="Or choose a product.")
    badge_text = models.CharField(max_length=60, blank=True, help_text="Optional badge text.")
    badge_color = models.CharField(max_length=7, blank=True, help_text="Optional badge colour.")
    card_color = models.CharField(max_length=7, blank=True, help_text="Optional card fill override.")
    text_color = models.CharField(max_length=7, blank=True, help_text="Optional card text override.")
    border_color = models.CharField(max_length=7, blank=True, help_text="Optional card border colour.")
    hover_effect = models.CharField(max_length=15, choices=HOVERS, default="lift", help_text="Small effect when a visitor points at the card.")
    size = models.CharField(max_length=10, choices=SIZES, default="normal", help_text="Card layout size.")
    is_visible = models.BooleanField(default=True, help_text="Hide this card without deleting it.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first.")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    def get_link(self):
        if self.linked_page_id:
            return self.linked_page.get_absolute_url()
        if self.linked_category_id:
            return self.linked_category.get_absolute_url()
        if self.linked_product_id:
            return self.linked_product.get_absolute_url()
        return self.link_url


class MenuItem(models.Model):
    MENUS = [("sidebar", "Sidebar"), ("footer", "Footer"), ("topbar", "Top bar")]
    LINK_TYPES = [("page", "Page"), ("category", "Category"), ("product", "Product"), ("url", "Custom URL"), ("whatsapp", "WhatsApp")]
    BADGES = [("none", "None"), ("cart", "Cart count"), ("dot", "Dot"), ("text", "Text")]
    menu = models.CharField(max_length=10, choices=MENUS, help_text="Choose which menu displays this item.")
    group_label = models.CharField(max_length=80, blank=True, help_text="Optional group heading, such as SHOP.")
    label = models.CharField(max_length=100, help_text="Text visitors see for this link.")
    icon = models.CharField(max_length=60, blank=True, help_text="Optional Bootstrap Icons name.")
    link_type = models.CharField(max_length=10, choices=LINK_TYPES, default="url", help_text="Choose the destination type.")
    page = models.ForeignKey(Page, on_delete=models.SET_NULL, null=True, blank=True, help_text="Select a CMS page.")
    category = models.ForeignKey("shop.Category", on_delete=models.SET_NULL, null=True, blank=True, help_text="Select a shop category.")
    product = models.ForeignKey("shop.Product", on_delete=models.SET_NULL, null=True, blank=True, help_text="Select a product.")
    custom_url = models.CharField(max_length=300, blank=True, help_text="Enter a local path or full external URL.")
    badge = models.CharField(max_length=8, choices=BADGES, default="none", help_text="Optional cart count or marker.")
    badge_text = models.CharField(max_length=40, blank=True, help_text="Text shown when the badge type is Text.")
    parent = models.ForeignKey("self", on_delete=models.CASCADE, null=True, blank=True, related_name="children", help_text="Choose a parent to create a submenu item.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first.")
    is_visible = models.BooleanField(default=True, help_text="Hide this item without deleting it.")
    open_in_new_tab = models.BooleanField(default=False, help_text="Use for external destinations.")

    class Meta:
        ordering = ["menu", "order", "id"]

    def __str__(self):
        return self.label

    def get_url(self, whatsapp_number="254708207599"):
        if self.link_type == "page" and self.page_id:
            return self.page.get_absolute_url()
        if self.link_type == "category" and self.category_id:
            return self.category.get_absolute_url()
        if self.link_type == "product" and self.product_id:
            return self.product.get_absolute_url()
        if self.link_type == "whatsapp":
            return f"https://wa.me/{whatsapp_number}"
        return self.custom_url or "#"


class FAQItem(models.Model):
    question = models.CharField(max_length=240, help_text="Question shown to visitors.")
    answer = models.TextField(help_text="Answer to the question.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first.")
    active = models.BooleanField(default=True, help_text="Show this FAQ.")

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.question


class Testimonial(models.Model):
    customer_name = models.CharField(max_length=120, help_text="Customer name or initials.")
    quote = models.TextField(help_text="Customer feedback.")
    role = models.CharField(max_length=120, blank=True, help_text="Optional role or organisation.")
    active = models.BooleanField(default=True, help_text="Show this testimonial.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers appear first.")

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.customer_name


class EmailTemplate(models.Model):
    key = models.CharField(max_length=50, unique=True, help_text="Internal key such as order_owner or order_customer.")
    subject = models.CharField(max_length=180, help_text="Email subject. Variables use Django template syntax.")
    body = models.TextField(help_text="Email body. Variables use Django template syntax.")
    active = models.BooleanField(default=True, help_text="Use this email template.")

    def __str__(self):
        return self.key


class Redirect(models.Model):
    old_path = models.CharField(max_length=300, unique=True, help_text="The previous path visitors may have bookmarked.")
    new_path = models.CharField(max_length=300, help_text="The path they should be sent to.")
    permanent = models.BooleanField(default=True, help_text="Use a permanent redirect.")

    def __str__(self):
        return f"{self.old_path} → {self.new_path}"
