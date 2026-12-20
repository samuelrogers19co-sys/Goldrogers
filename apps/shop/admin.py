from django import forms
from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from unfold.admin import ModelAdmin
from .models import Category, Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1
    readonly_fields = ("preview",)

    def preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width:70px;height:70px;object-fit:cover;border-radius:8px">', obj.image.url)
        return ""


class ProductAdminForm(forms.ModelForm):
    platforms = forms.MultipleChoiceField(
        choices=Product.PLATFORMS,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Select every supported platform.",
    )

    class Meta:
        model = Product
        fields = "__all__"


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ("name", "slug", "order", "active", "view_on_site")
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("order", "active")

    def view_on_site(self, obj):
        return format_html('<a href="{}" target="_blank" rel="noopener">View on site</a>', obj.get_absolute_url())
    view_on_site.short_description = "Page preview"


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    form = ProductAdminForm
    list_display = ("thumb", "name", "listing_type", "category", "price", "active", "view_on_site")
    list_filter = ("listing_type", "source", "active", "in_stock", "category", "featured")
    search_fields = ("name", "short_spec")
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("active",)
    inlines = [ProductImageInline]
    actions = ("mark_in_stock", "mark_out_of_stock", "activate", "deactivate")
    fieldsets = (
        ("Listing", {"fields": ("name", "slug", "category", "listing_type", "source", "active", "featured", "promotion_badge", "order")}),
        ("Description", {"fields": ("short_spec", "description", "specs")}),
        ("Price and inventory", {"fields": ("price", "old_price", "stock", "in_stock", "warranty")}),
        ("Digital product details", {"fields": (
            "digital_file", "what_is_included", "file_formats", "compatibility",
            "platforms", "license_type", "version", "file_size", "last_updated",
            "demo_video_url", "refund_policy_url",
        )}),
        ("External listing details", {"fields": ("external_url", "button_text", "affiliate_disclosure")}),
        ("Product image and background", {"classes": ("collapse",), "fields": (
            "image", "image_asset", "bg_type", "bg_color", "gradient_from", "gradient_to",
            "gradient_angle", "bg_image", "bg_image_mobile", "bg_video", "video_on_mobile",
            "bg_position", "bg_size", "parallax", "overlay_color", "overlay_opacity",
            "blur_px", "glass", "glass_opacity", "glass_blur",
        )}),
    )

    def thumb(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width:48px;height:48px;object-fit:cover;border-radius:8px">', obj.image.url)
        return "—"
    thumb.short_description = "Image"

    def view_on_site(self, obj):
        return format_html('<a href="{}" target="_blank" rel="noopener">View on site</a>', obj.get_absolute_url())
    view_on_site.short_description = "Page preview"

    @admin.action(description="Mark selected products in stock")
    def mark_in_stock(self, request, queryset):
        queryset.update(in_stock=True)

    @admin.action(description="Mark selected products out of stock")
    def mark_out_of_stock(self, request, queryset):
        queryset.update(in_stock=False)

    @admin.action(description="Activate selected products")
    def activate(self, request, queryset):
        queryset.update(active=True)

    @admin.action(description="Deactivate selected products")
    def deactivate(self, request, queryset):
        queryset.update(active=False)

# Register your models here.
