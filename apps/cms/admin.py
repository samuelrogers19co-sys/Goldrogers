from django import forms
from django.db import models
from django.contrib import admin, messages
from django.contrib.auth.models import Group, Permission
from django.core.cache import cache
from django.db.models import Count
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from adminsortable2.admin import SortableAdminMixin, SortableInlineAdminMixin
from unfold.admin import ModelAdmin, StackedInline, TabularInline

from .models import (
    Card, EmailTemplate, FAQItem, MediaAsset, MenuItem, Page, Palette,
    Redirect, Section, SiteSettings, Testimonial, Theme,
)


COLOR_FIELDS = {
    "primary", "secondary", "background", "surface", "text", "muted_text", "border", "link",
    "success", "warning", "danger", "button_text_color_on_primary", "sidebar_tint",
    "sidebar_glow_color", "sidebar_active_pill_color", "bg_color", "gradient_from",
    "gradient_to", "overlay_color", "announcement_bg", "announcement_text_color",
    "badge_color", "card_color", "text_color", "border_color",
}


class ColorTextWidget(forms.Widget):
    def render(self, name, value, attrs=None, renderer=None):
        attrs = attrs or {}
        value = value if isinstance(value, str) and len(value) == 7 and value.startswith("#") else "#081428"
        field_id = attrs.get("id", "")
        return format_html(
            '<span class="cms-color-control"><input type="color" name="{}" id="{}-picker" value="{}" aria-label="Colour picker">'
            '<input type="text" name="{}" id="{}" value="{}" maxlength="7" pattern="#[0-9A-Fa-f]{{6}}" aria-label="Hex colour"></span>',
            name, field_id, value, name, field_id, value,
        )


class ColorPickerAdminMixin:
    class Media:
        js = ("js/color-picker.js",)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name in COLOR_FIELDS:
            kwargs["widget"] = ColorTextWidget()
        return super().formfield_for_dbfield(db_field, request, **kwargs)


@admin.register(MediaAsset)
class MediaAssetAdmin(ColorPickerAdminMixin, ModelAdmin):
    list_display = ("thumbnail", "title", "kind", "copy_url", "uploaded_at")
    list_filter = ("kind", "uploaded_at")
    search_fields = ("title", "alt_text")
    readonly_fields = ("thumbnail", "copy_url", "usage_list", "uploaded_at", "variants")
    fieldsets = (
        ("Media file", {"fields": ("title", "kind", "file", "poster", "alt_text", "thumbnail", "copy_url")}),
        ("Where it is used", {"classes": ("collapse",), "fields": ("usage_list", "uploaded_at", "variants")}),
    )

    def thumbnail(self, obj):
        if obj.kind == "image" and obj.file:
            return format_html('<img src="{}" style="max-width:160px;max-height:100px;border-radius:8px" alt="">', obj.file.url)
        if obj.poster_id:
            return format_html('<img src="{}" style="max-width:160px;max-height:100px;border-radius:8px" alt="">', obj.poster.file.url)
        return "Video poster not set"
    thumbnail.short_description = "Preview"

    def copy_url(self, obj):
        if obj.file:
            return format_html('<a href="{}" target="_blank" rel="noopener">Open / copy URL</a>', obj.file.url)
        return "—"
    copy_url.short_description = "File URL"

    def usage_list(self, obj):
        used = obj.in_use
        return mark_safe("<br>".join(str(value) for value in used)) if used else "Not currently used"
    usage_list.short_description = "In use on"


@admin.register(Palette)
class PaletteAdmin(ColorPickerAdminMixin, ModelAdmin):
    list_display = ("name", "background", "primary", "text")
    search_fields = ("name",)
    readonly_fields = ()
    save_as = True


class SiteSettingsAdmin(ColorPickerAdminMixin, ModelAdmin):
    fieldsets = (
        ("Brand and logo", {"fields": ("brand_name", "tagline", "logo_full", "logo_light", "logo_dark", "logo_monogram", "favicon", "home_page")}),
        ("Contact details", {"fields": ("phone", "whatsapp_number", "email", "address", "maps_link", "opening_hours", "facebook", "instagram", "x_url", "tiktok", "youtube", "linkedin")}),
        ("Footer and announcements", {"fields": ("footer_text", "copyright_text", "announcement_enabled", "announcement_text", "announcement_link", "announcement_bg", "announcement_text_color", "announcement_start", "announcement_end")}),
        ("Search and messaging", {"fields": ("currency_symbol", "cookie_notice", "default_seo_title", "default_seo_description", "default_share_image", "whatsapp_default_message", "order_email_recipients")}),
        ("Background design", {"classes": ("collapse",), "fields": ("bg_type", "bg_color", "gradient_from", "gradient_to", "gradient_angle", "bg_image", "bg_image_mobile", "bg_video", "video_on_mobile", "bg_position", "bg_size", "parallax", "overlay_color", "overlay_opacity", "blur_px", "glass", "glass_opacity", "glass_blur")}),
        ("Uploads and maintenance", {"classes": ("collapse",), "fields": ("max_image_mb", "max_video_mb", "auto_categories_in_shop_menu", "labels", "maintenance_mode", "maintenance_message")}),
    )
    save_as = False

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(SiteSettings, SiteSettingsAdmin)


class CardInline(ColorPickerAdminMixin, SortableInlineAdminMixin, TabularInline):
    model = Card
    extra = 0
    fields = ("title", "text", "icon", "image", "link_label", "link_url", "order", "is_visible")
    show_change_link = True


class SectionInline(ColorPickerAdminMixin, SortableInlineAdminMixin, StackedInline):
    model = Section
    extra = 0
    show_change_link = True
    inlines = [CardInline]
    fieldsets = (
        ("Section content", {"fields": ("section_type", "eyebrow", "heading", "subheading", "body", "alignment", "columns", "order", "is_visible", "show_on")}),
        ("Display and background", {"classes": ("collapse",), "fields": ("padding_top", "padding_bottom", "text_mode", "container_width", "anchor_id", "product_count", "category", "bg_type", "bg_color", "gradient_from", "gradient_to", "gradient_angle", "bg_image", "bg_image_mobile", "bg_video", "video_on_mobile", "bg_position", "bg_size", "parallax", "overlay_color", "overlay_opacity", "blur_px", "glass", "glass_opacity", "glass_blur", "custom_html")}),
    )

    def get_fieldsets(self, request, obj=None):
        if not request.user.is_superuser:
            return tuple(
                (name, {**options, "fields": tuple(field for field in options["fields"] if field != "custom_html")})
                for name, options in self.fieldsets
            )
        return self.fieldsets


@admin.register(Page)
class PageAdmin(ColorPickerAdminMixin, SortableAdminMixin, ModelAdmin):
    list_display = ("title", "slug", "order", "is_published", "show_in_menu", "view_on_site")
    list_filter = ("is_published", "show_in_menu", "template")
    search_fields = ("title", "slug", "hero_heading")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [SectionInline]
    save_as = True
    readonly_fields = ("video_background_warning",)
    fieldsets = (
        ("Page details", {"fields": ("title", "slug", "is_published", "show_in_menu", "template")}),
        ("Hero content", {"fields": ("hero_heading", "hero_subheading", "button_one_label", "button_one_link", "button_one_style", "button_two_label", "button_two_link", "button_two_style")}),
        ("Media guidance", {"fields": ("video_background_warning",)}),
        ("Hero background", {"classes": ("collapse",), "fields": ("bg_type", "bg_color", "gradient_from", "gradient_to", "gradient_angle", "bg_image", "bg_image_mobile", "bg_video", "video_on_mobile", "bg_position", "bg_size", "parallax", "overlay_color", "overlay_opacity", "blur_px", "glass", "glass_opacity", "glass_blur")}),
        ("Search appearance", {"classes": ("collapse",), "fields": ("seo_title", "seo_description", "share_image")}),
    )

    def view_on_site(self, obj):
        return format_html('<a href="{}" target="_blank">View on site</a>', obj.get_absolute_url())
    view_on_site.short_description = "Page preview"

    def video_background_warning(self, obj):
        if not obj.pk:
            return "A page may have up to two video backgrounds, including the hero."
        count = obj.sections.filter(bg_type="video").count() + int(obj.bg_type == "video")
        if count > 2:
            return f"Warning: this page has {count} video backgrounds. Only two are allowed."
        return f"{count} of 2 video backgrounds used."
    video_background_warning.short_description = "Video backgrounds"

@admin.register(Section)
class SectionAdmin(ColorPickerAdminMixin, SortableAdminMixin, ModelAdmin):
    list_display = ("heading", "page", "section_type", "order", "is_visible")
    list_filter = ("section_type", "is_visible", "page")
    search_fields = ("heading", "eyebrow", "body")
    inlines = [CardInline]
    save_as = True

    def get_exclude(self, request, obj=None):
        excluded = list(super().get_exclude(request, obj) or [])
        if not request.user.is_superuser:
            excluded.append("custom_html")
        return excluded


@admin.register(Card)
class CardAdmin(ColorPickerAdminMixin, SortableAdminMixin, ModelAdmin):
    list_display = ("title", "section", "order", "is_visible", "preview_image")
    list_filter = ("is_visible", "hover_effect", "size")
    search_fields = ("title", "text")
    save_as = True
    readonly_fields = ("preview_image",)

    def preview_image(self, obj):
        if obj.image_id:
            return format_html('<img src="{}" style="width:60px;height:60px;object-fit:cover;border-radius:6px" alt="">', obj.image.file.url)
        return "—"
    preview_image.short_description = "Image preview"


@admin.register(MenuItem)
class MenuItemAdmin(SortableAdminMixin, ModelAdmin):
    list_display = ("label", "menu", "group_label", "parent", "link_type", "order", "is_visible")
    list_filter = ("menu", "group_label", "link_type", "is_visible")
    search_fields = ("label", "group_label", "custom_url")
    save_as = True


@admin.register(Theme)
class ThemeAdmin(ColorPickerAdminMixin, ModelAdmin):
    list_display = ("name", "is_active", "preview_link", "heading_font", "body_font")
    list_filter = ("is_active", "button_style", "animation_level")
    search_fields = ("name",)
    save_as = True
    actions = ("activate_selected", "duplicate_selected", "reset_gold_default")
    fieldsets = (
        ("Theme name and colours", {"fields": ("name", "is_active", "dark_palette", "light_palette")}),
        ("Type and effects", {"fields": ("heading_font", "body_font", "base_font_size", "radius_px", "glass_default_opacity", "glass_default_blur", "shadow_strength", "button_style", "animation_level")}),
        ("Sidebar appearance", {"fields": ("sidebar_tint", "sidebar_opacity", "sidebar_blur", "sidebar_glow_color", "sidebar_active_pill_color", "sidebar_width_expanded", "sidebar_width_collapsed")}),
        ("Sidebar background", {"classes": ("collapse",), "fields": ("bg_type", "bg_color", "gradient_from", "gradient_to", "gradient_angle", "bg_image", "bg_image_mobile", "bg_video", "video_on_mobile", "bg_position", "bg_size", "parallax", "overlay_color", "overlay_opacity", "blur_px", "glass", "glass_opacity", "glass_blur")}),
        ("Advanced settings", {"classes": ("collapse",), "fields": ("custom_css",)}),
    )

    def get_readonly_fields(self, request, obj=None):
        if not request.user.is_superuser:
            return ("custom_css",)
        return ()

    def preview_link(self, obj):
        return format_html('<a href="{}?preview_theme={}" target="_blank" rel="noopener">Preview</a>', reverse("core:home"), obj.pk)
    preview_link.short_description = "Try this theme"

    @admin.action(description="Activate selected theme")
    def activate_selected(self, request, queryset):
        theme = queryset.first()
        if theme:
            theme.activate()
            cache.delete("cms_active_theme")
            self.message_user(request, f"{theme.name} is now active.", messages.SUCCESS)

    @admin.action(description="Duplicate selected theme")
    def duplicate_selected(self, request, queryset):
        for theme in queryset:
            theme.pk = None
            theme.name = f"{theme.name} copy"
            theme.is_active = False
            theme.custom_css = ""
            theme.save()

    @admin.action(description="Reset selected theme to Gold Rogers defaults")
    def reset_gold_default(self, request, queryset):
        dark, _ = Palette.objects.get_or_create(name="Gold Rogers Navy Dark")
        light, _ = Palette.objects.get_or_create(name="Gold Rogers Ice Light", defaults={"background": "#EEF5FB", "surface": "#FFFFFF", "text": "#081428", "muted_text": "#4C627C", "link": "#23658D"})
        for theme in queryset:
            theme.dark_palette = dark
            theme.light_palette = light
            theme.radius_px = 16
            theme.heading_font = "Poppins"
            theme.body_font = "Inter"
            theme.save()
        self.message_user(request, "Selected theme settings were reset.", messages.SUCCESS)


@admin.register(FAQItem)
class FAQItemAdmin(SortableAdminMixin, ModelAdmin):
    list_display = ("question", "order", "active")
    list_filter = ("active",)
    search_fields = ("question", "answer")


@admin.register(Testimonial)
class TestimonialAdmin(SortableAdminMixin, ModelAdmin):
    list_display = ("customer_name", "role", "order", "active")
    list_filter = ("active",)
    search_fields = ("customer_name", "quote", "role")


@admin.register(EmailTemplate)
class EmailTemplateAdmin(ModelAdmin):
    list_display = ("key", "subject", "active")
    list_filter = ("active",)
    search_fields = ("key", "subject", "body")


@admin.register(Redirect)
class RedirectAdmin(ModelAdmin):
    list_display = ("old_path", "new_path", "permanent")
    search_fields = ("old_path", "new_path")


# Register your models here.
