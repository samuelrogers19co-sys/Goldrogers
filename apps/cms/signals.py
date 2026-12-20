from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from apps.shop.models import Category
from .models import (
    Card, FAQItem, MediaAsset, MenuItem, Page, Palette, Section,
    SiteSettings, Testimonial, Theme,
)


@receiver([post_save, post_delete], sender=Theme)
@receiver([post_save, post_delete], sender=Palette)
@receiver([post_save, post_delete], sender=SiteSettings)
@receiver([post_save, post_delete], sender=MenuItem)
@receiver([post_save, post_delete], sender=Page)
@receiver([post_save, post_delete], sender=Section)
@receiver([post_save, post_delete], sender=Card)
@receiver([post_save, post_delete], sender=MediaAsset)
@receiver([post_save, post_delete], sender=FAQItem)
@receiver([post_save, post_delete], sender=Testimonial)
def clear_cms_cache(sender, **kwargs):
    cache.delete_many(["cms_site_settings", "cms_active_theme", "cms_active_theme_css", "cms_menus"])


@receiver([post_save, post_delete], sender=Category)
def clear_category_menu_cache(sender, **kwargs):
    cache.delete("cms_menus")
