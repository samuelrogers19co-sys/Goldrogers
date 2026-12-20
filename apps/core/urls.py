from django.urls import path
from django.views.generic import TemplateView
from . import views

app_name = "core"
urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("faq/", views.faq, name="faq"),
    path("privacy-policy/", views.legal, {"slug": "privacy-policy"}, name="privacy"),
    path("terms-and-conditions/", views.legal, {"slug": "terms-and-conditions"}, name="terms"),
]
