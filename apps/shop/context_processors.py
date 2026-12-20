from django.core.cache import cache
from .models import Category


def shop_context(request):
    categories = cache.get("goldrogers_categories")
    if categories is None:
        categories = list(Category.objects.filter(active=True).values("name", "slug"))
        cache.set("goldrogers_categories", categories, 300)
    return {"sidebar_categories": categories}
