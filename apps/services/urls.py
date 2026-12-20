from django.urls import path
from . import views

app_name = "services"
urlpatterns = [
    path("", views.service_list, name="list"),
    path("quote/", views.quote, name="quote"),
    path("<slug:slug>/", views.service_detail, name="detail"),
]
