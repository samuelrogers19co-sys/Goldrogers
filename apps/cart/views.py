from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from apps.shop.models import Product


def cart_detail(request):
    cart = request.session.get("cart", {})
    items = []
    subtotal = 0
    for product_id, quantity in cart.items():
        product = Product.objects.filter(
            id=product_id,
            active=True,
            listing_type__in=Product.CART_LISTING_TYPES,
        ).first()
        if product:
            quantity = int(quantity)
            line_total = product.price * quantity
            subtotal += line_total
            items.append({"product": product, "quantity": quantity, "line_total": line_total})
    return render(request, "cart/detail.html", {"items": items, "subtotal": subtotal})


def cart_add(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        active=True,
        listing_type__in=Product.CART_LISTING_TYPES,
    )
    cart = request.session.get("cart", {})
    key = str(product_id)
    cart[key] = int(cart.get(key, 0)) + max(1, int(request.POST.get("quantity", 1)))
    request.session["cart"] = cart
    request.session.modified = True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"count": sum(int(v) for v in cart.values())})
    return redirect("cart:detail")


def cart_update(request, product_id):
    get_object_or_404(
        Product,
        id=product_id,
        listing_type__in=Product.CART_LISTING_TYPES,
    )
    cart = request.session.get("cart", {})
    quantity = max(1, int(request.POST.get("quantity", 1)))
    cart[str(product_id)] = quantity
    request.session["cart"] = cart
    request.session.modified = True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"count": sum(int(v) for v in cart.values())})
    return redirect("cart:detail")


def cart_remove(request, product_id):
    cart = request.session.get("cart", {})
    cart.pop(str(product_id), None)
    request.session["cart"] = cart
    request.session.modified = True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"count": sum(int(v) for v in cart.values())})
    return redirect("cart:detail")

# Create your views here.
