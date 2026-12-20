from django.urls import path
from . import views

app_name = "shop"
urlpatterns = [
    path("", views.shop_list, name="list"),
    path("category/<slug:slug>/", views.category_detail, name="category"),
    path("product/<slug:slug>/", views.product_detail, name="product"),
]
