from django.urls import path
from . import views

app_name = "orders"
urlpatterns = [
    path("", views.checkout, name="checkout"),
    path("success/", views.success, name="success"),
    path("download/<str:token>/", views.download, name="download"),
]
