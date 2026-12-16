from django.contrib.auth.models import AbstractUser
from django.contrib.postgres.fields import ArrayField
from django.db import models
import uuid
import secrets


def generate_selection_code():
    return str(secrets.randbelow(900000) + 100000)


class User(AbstractUser):
    PLAN_CHOICES = [
        ("studio", "Studio"),
        ("lab", "Lab"),
    ]

    ROLE_CHOICES = [
        ("admin", "Admin"),
        ("studio", "Studio"),
    ]

    id = models.AutoField(primary_key=True)
    user_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)

    # user info
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    dob = models.DateField(null=True, blank=True)

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, unique=True)
    password = models.CharField(max_length=255)

    # studio detals
    studio_name = models.CharField(max_length=255, blank=True)
    plan = models.CharField(
        max_length=20,
        choices=PLAN_CHOICES,
        default="studio",
    )

    # social link
    whatsapp_number = models.CharField(max_length=20, blank=True)
    instagram_url = models.URLField(blank=True)
    facebook_url = models.URLField(blank=True)
    watermark_enabled = models.BooleanField(default=True)
    watermark_text = models.CharField(max_length=120, blank=True, default="")
    watermark_position = models.CharField(max_length=20, blank=True, default="bottom-right")
    watermark_opacity = models.FloatField(default=0.45)
    watermark_include_logo = models.BooleanField(default=True)
    watermark_logo_url = models.CharField(max_length=500, blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.UUIDField(null=True, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default="studio")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        db_table = "users"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.email


class Plan(models.Model):
    PLAN_TYPE_CHOICES = [
        ("studio", "Studio"),
        ("lab", "Lab"),
    ]
    PRODUCT_CHOICES = [
        ("flipbook", "Flipbook"),
        ("photo_selection", "Photo Selection"),
        ("all", "All"),
    ]

    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100)
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPE_CHOICES)
    product = models.CharField(
        max_length=20,
        choices=PRODUCT_CHOICES,
        default="flipbook",
    )

    price = models.DecimalField(max_digits=10, decimal_places=2)
    credit = models.PositiveIntegerField()
    validity_days = models.PositiveIntegerField()
    features = ArrayField(
        models.TextField(),
        default=list,
        blank=True,
        help_text="List of text items describing this plan",
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "plans"
        ordering = ["price"]

    def __str__(self):
        return f"{self.name} - {self.plan_type}"


class UserPlan(models.Model):
    STATUS_CHOICES = [
        ("active", "Active"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
    ]

    id = models.AutoField(primary_key=True)

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="user_plans",
    )

    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        related_name="user_plans",
    )

    start_date = models.DateTimeField()
    expiry_date = models.DateTimeField()
    credits_total = models.PositiveIntegerField(default=0)
    credits_used = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "user_plans"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} - {self.plan.name}"


class Order(models.Model):
    PAYMENT_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
        ("refunded", "Refunded"),
    ]

    id = models.AutoField(primary_key=True)

    order_name = models.CharField(
        max_length=20,
        unique=True,
        editable=False,
        db_index=True,
    )

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="orders",
    )

    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        related_name="orders",
    )

    user_plan = models.ForeignKey(
        UserPlan,
        on_delete=models.PROTECT,
        related_name="orders",
        null=True,
        blank=True,
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="pending",
    )

    gateway_order_id = models.CharField(
        max_length=255,
        blank=True,
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )
    updated_at = models.DateTimeField(
        auto_now=True,
    )
    created_by = models.UUIDField(
        null=True,
        blank=True,
    )
    updated_by = models.UUIDField(
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "orders"
        ordering = ["-created_at"]

    def __str__(self):
        return self.order_name


class PaymentTransaction(models.Model):
    PAYMENT_STATUS_CHOICES = [
        ("success", "Success"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    id = models.AutoField(primary_key=True)

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="payment_transactions",
    )

    gateway_payment_id = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
    )

    gateway_signature = models.TextField(
        blank=True,
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
    )

    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
    )

    payment_method = models.CharField(
        max_length=50,
        blank=True,
    )

    gateway_response = models.JSONField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        db_table = "payment_transactions"
        ordering = ["-created_at"]

    def __str__(self):
        return self.gateway_payment_id


class Song(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=100, blank=True, default="")
    description = models.TextField(blank=True)
    audio_url = models.CharField(max_length=2048)
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "songs"
        ordering = ["category", "name"]

    def __str__(self) -> str:
        return self.name


class Flipbook(models.Model):
    id = models.AutoField(primary_key=True)

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="flipbooks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    date = models.DateField()

    studio_name = models.CharField(max_length=255, blank=True)

    whatsapp_number = models.CharField(max_length=20, blank=True, null=True)
    instagram_url = models.URLField(blank=True, null=True)
    facebook_url = models.URLField(blank=True, null=True)

    total_pages = models.PositiveIntegerField(default=0)
    flip_id = models.CharField(max_length=20, unique=True, db_index=True, editable=False)
    song = models.ForeignKey(
        Song,
        on_delete=models.PROTECT,
        related_name="flipbooks",
        null=True,
        blank=True,
    )
    song_start = models.FloatField(null=True, blank=True)
    song_end = models.FloatField(null=True, blank=True)

    active_until = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    view_count = models.PositiveIntegerField(default=0)
    like_count = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "flipbooks"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class FlipbookPage(models.Model):
    COVER_TYPE_CHOICES = [
        ("front", "Front"),
        ("middle", "Middle"),
        ("back", "Back"),
    ]

    id = models.AutoField(primary_key=True)

    flipbook = models.ForeignKey(
        Flipbook,
        on_delete=models.CASCADE,
        related_name="pages",
    )
    page_number = models.PositiveIntegerField()

    image_url = models.URLField(max_length=2048, blank=True)
    cover_type = models.CharField(max_length=20, choices=COVER_TYPE_CHOICES)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.UUIDField(null=True, blank=True)
    updated_by = models.UUIDField(null=True, blank=True)

    class Meta:
        db_table = "flipbook_pages"
        ordering = ["page_number"]
        unique_together = ("flipbook", "page_number")

    def __str__(self) -> str:
        return f"{self.flipbook.title} — page {self.page_number}"


class FlipbookEngagement(models.Model):
    id = models.AutoField(primary_key=True)
    flipbook = models.ForeignKey(
        Flipbook,
        on_delete=models.CASCADE,
        related_name="engagements",
    )
    visitor_id = models.UUIDField()
    viewed = models.BooleanField(default=False)
    liked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "flipbook_engagements"
        constraints = [
            models.UniqueConstraint(
                fields=["flipbook", "visitor_id"],
                name="uniq_flipbook_visitor",
            )
        ]

    def __str__(self) -> str:
        return f"{self.flipbook_id} — {self.visitor_id}"


class CreditTransaction(models.Model):
    CREDIT_TYPE_CHOICES = [
        ("free", "Free"),
        ("purchase", "Purchase"),
        ("usage", "Usage"),
        ("expiry", "Expiry"),
        ("refund", "Refund"),
        ("adjustment", "Adjustment"),
    ]

    id = models.AutoField(primary_key=True)

    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="credit_transactions",
    )

    credit_type = models.CharField(
        max_length=20,
        choices=CREDIT_TYPE_CHOICES,
    )

    credits = models.IntegerField()

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="credit_transactions",
        null=True,
        blank=True,
    )

    flipbook = models.ForeignKey(
        Flipbook,
        on_delete=models.PROTECT,
        related_name="credit_transactions",
        null=True,
        blank=True,
    )

    user_plan = models.ForeignKey(
        UserPlan,
        on_delete=models.PROTECT,
        related_name="credit_transactions",
        null=True,
        blank=True,
    )

    expiry_date = models.DateTimeField(
        null=True,
        blank=True,
    )

    description = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    created_by = models.UUIDField(
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "credit_transactions"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} - {self.credits} credits"


class Setting(models.Model):
    id = models.AutoField(primary_key=True)
    key = models.CharField(max_length=100, unique=True)
    value = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "settings"

    def __str__(self):
        return self.key


class ContactUs(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    email = models.EmailField()
    phone_number = models.CharField(max_length=20)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "contact_us"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} <{self.email}>"


class PasswordResetToken(models.Model):
    id = models.AutoField(primary_key=True)

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
    )
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "password_reset_tokens"
        ordering = ["-id"]

    def __str__(self):
        return f"{self.user.email} reset token"


class PhotoSelection(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="photo_selections")
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    access_code = models.CharField(max_length=6, unique=True, default=generate_selection_code, editable=False)
    client_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=30, blank=True)
    whatsapp = models.CharField(max_length=30, blank=True, default="")
    client_email = models.CharField(max_length=255, blank=True, default="")
    event_date = models.DateField(null=True, blank=True)
    selection_deadline = models.DateField(null=True, blank=True)
    reopen_requested_at = models.DateTimeField(null=True, blank=True)
    photographer_notes = models.TextField(blank=True, default="")
    folder_name = models.CharField(max_length=255)
    original_folder_path = models.CharField(max_length=2048)
    selection_mode = models.CharField(max_length=20, default="UNLIMITED")
    required_photos = models.PositiveIntegerField(default=100)
    included_photos = models.PositiveIntegerField(default=100)
    allow_extra_photos = models.BooleanField(default=True)
    strict_limit = models.BooleanField(default=False)
    max_selection_limit = models.PositiveIntegerField(default=100)
    photos_per_sheet = models.PositiveIntegerField(default=4)
    included_sheets = models.PositiveIntegerField(default=25)
    enable_extra_photo_pricing = models.BooleanField(default=False)
    extra_photo_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    enable_extra_sheet_pricing = models.BooleanField(default=False)
    extra_sheet_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    rules_configured = models.BooleanField(default=False)
    wizard_step = models.PositiveSmallIntegerField(default=1)
    welcome_message = models.TextField(blank=True, default="")
    client_download_enabled = models.BooleanField(default=True)
    watermark_kind = models.CharField(max_length=10, blank=True, default="")
    watermark_text = models.CharField(max_length=120, blank=True, default="")
    watermark_logo_url = models.CharField(max_length=500, blank=True, default="")
    confirmed_by_name = models.CharField(max_length=255, blank=True)
    confirmation_notes = models.TextField(blank=True)
    confirmed_selected_count = models.PositiveIntegerField(default=0)
    extra_photos_count = models.PositiveIntegerField(default=0)
    extra_sheets_count = models.PositiveIntegerField(default=0)
    estimated_sheets = models.PositiveIntegerField(default=0)
    extra_photo_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    extra_sheet_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_extra_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, default="draft", choices=[("draft", "Draft"), ("pending", "Pending"), ("selected", "Selected")])
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class SelectionPhoto(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    album = models.ForeignKey(PhotoSelection, on_delete=models.CASCADE, related_name="photos")
    original_name = models.CharField(max_length=255)
    original_relative_path = models.CharField(max_length=2048, blank=True)
    category = models.CharField(max_length=100, blank=True, default="")
    image_url = models.CharField(max_length=2048)
    drive_file_id = models.CharField(max_length=255)
    selected = models.BooleanField(default=False)
    rating = models.PositiveSmallIntegerField(default=0)
    cover_type = models.CharField(max_length=5, blank=True)
    notes = models.TextField(blank=True)
    rotation = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["original_name"]
        constraints = [models.UniqueConstraint(fields=["album", "original_relative_path"], name="unique_selection_relative_path")]
