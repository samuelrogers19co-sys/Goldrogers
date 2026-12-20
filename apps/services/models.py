from django.db import models
from django.urls import reverse
from apps.cms.models import BackgroundMixin, MediaAsset


class Service(BackgroundMixin):
    title = models.CharField(max_length=150)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=80, default="bi-globe")
    short_description = models.TextField()
    long_description = models.TextField(blank=True)
    image = models.ImageField(upload_to="services/", blank=True)
    image_asset = models.ForeignKey(MediaAsset, on_delete=models.SET_NULL, null=True, blank=True, related_name="services", limit_choices_to={"kind": "image"}, help_text="Optional media-library service image.")
    who_its_for = models.CharField(max_length=300, blank=True)
    deliverables = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("services:detail", args=[self.slug])


class ServicePackage(models.Model):
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="packages")
    name = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    features = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.service.title} - {self.name}"


class QuoteRequest(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True, blank=True)
    budget_range = models.CharField(max_length=100, blank=True)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

# Create your models here.
