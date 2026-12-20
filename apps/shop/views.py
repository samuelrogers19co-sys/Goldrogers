from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from .models import Category, Product


def shop_list(request):
    products = Product.objects.filter(active=True).select_related("category").prefetch_related("images")
    category_slug = request.GET.get("category")
    query = request.GET.get("q")
    if category_slug:
        products = products.filter(category__slug=category_slug)
    if query:
        products = products.filter(Q(name__icontains=query) | Q(short_spec__icontains=query))
    if request.GET.get("stock"):
        products = products.filter(in_stock=True)
    if request.GET.get("min_price"):
        products = products.filter(price__gte=request.GET["min_price"])
    if request.GET.get("max_price"):
        products = products.filter(price__lte=request.GET["max_price"])
    sort = request.GET.get("sort")
    products = products.order_by("price") if sort == "price_asc" else products.order_by("-price") if sort == "price_desc" else products.order_by("-created_at")
    page = Paginator(products, 12).get_page(request.GET.get("page"))
    return render(request, "shop/list.html", {"page": page, "categories": Category.objects.filter(active=True), "selected_category": category_slug})


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug, active=True)
    products = category.products.filter(active=True).select_related("category").prefetch_related("images")
    return render(request, "shop/category.html", {"category": category, "products": products})


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.select_related("category").prefetch_related("images"), slug=slug, active=True)
    related = Product.objects.filter(category=product.category, active=True).exclude(id=product.id).select_related("category")[:4]
    return render(request, "shop/detail.html", {"product": product, "related": related})

# Create your views here.
