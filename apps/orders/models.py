from django.db import models
from django.conf import settings
from django.db.models import Q


class DeliveryArea(models.Model):
    name = models.CharField(max_length=120)
    active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Order(models.Model):
    STATUS_CHOICES = [
        ("new", "New"),
        ("confirmed", "Confirmed"),
        ("out", "Out for delivery"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]
    PAYMENT_STATUS_CHOICES = [
        ("not_required", "Not required"),
        ("pending", "Awaiting manual verification"),
        ("verified", "Verified"),
        ("rejected", "Rejected"),
    ]
    reference = models.CharField(max_length=30, unique=True, editable=False)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    preferred_date = models.DateField(null=True, blank=True)
    preferred_time = models.TimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="new")
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="not_required",
        db_index=True,
    )
    payment_reference = models.CharField(max_length=80, blank=True)
    payment_review_due_at = models.DateTimeField(null=True, blank=True)
    payment_verified_at = models.DateTimeField(null=True, blank=True)
    payment_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_digital_orders",
    )
    payment_review_notes = models.TextField(blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    delivery_area = models.ForeignKey(
        DeliveryArea,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["payment_reference"],
                condition=~Q(payment_reference=""),
                name="unique_nonempty_payment_reference",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.reference:
            year = __import__("datetime").date.today().year
            last = Order.objects.filter(reference__startswith=f"GR-{year}-").order_by("-id").first()
            number = 123 if not last else int(last.reference.rsplit("-", 1)[-1]) + 1
            self.reference = f"GR-{year}-{number:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.reference

    @property
    def has_digital_items(self):
        return self.items.filter(listing_type__in=("digital_paid", "digital_free")).exists()

    @property
    def has_paid_digital_items(self):
        return self.items.filter(listing_type="digital_paid").exists()

    @property
    def has_physical_items(self):
        return self.items.exclude(
            listing_type__in=("digital_paid", "digital_free")
        ).exists()


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(
        "shop.Product",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )
    listing_type = models.CharField(max_length=20, default="physical")
    product_name = models.CharField(max_length=180)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    digital_file_name = models.CharField(max_length=255, blank=True)

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class DownloadGrant(models.Model):
    order_item = models.OneToOneField(
        OrderItem,
        on_delete=models.CASCADE,
        related_name="download_grant",
    )
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    max_downloads = models.PositiveSmallIntegerField(default=5)
    download_count = models.PositiveSmallIntegerField(default=0)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Download access for {self.order_item.product_name}"

# Create your models here.
