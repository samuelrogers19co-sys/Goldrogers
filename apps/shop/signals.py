from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Category, Product, ProductImage
from .utils import process_image_field


@receiver(post_save, sender=Category)
def process_category_image(sender, instance, **kwargs):
    if process_image_field(instance.image):
        instance.save(update_fields=["image"])


@receiver(post_save, sender=Product)
def process_product_image(sender, instance, **kwargs):
    if process_image_field(instance.image):
        instance.save(update_fields=["image"])


@receiver(post_save, sender=ProductImage)
def process_gallery_image(sender, instance, **kwargs):
    if process_image_field(instance.image):
        instance.save(update_fields=["image"])
