from django.db import models
from django.contrib.auth.models import User
import numpy as np
from django.utils.text import slugify
from django.dispatch import receiver
from django.db.models.signals import pre_save
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db.models import Sum
from django.core.mail import send_mail

# --- CATEGORY & PRODUCT ---
class Category(models.Model):
    sub_category = models.ForeignKey('self', on_delete=models.CASCADE, related_name='sub_categoryies', null=True, blank=True)
    is_sub = models.BooleanField(default=False)
    name = models.CharField(max_length=200, null=True)
    slug = models.SlugField(max_length=200, unique=True)

    def __str__(self):
        return self.name

class Product(models.Model):
    category = models.ManyToManyField('Category', related_name='product')
    name = models.CharField(max_length=200, null=True)
    price = models.FloatField()
    digital = models.BooleanField(default=False, null=True, blank=False)
    image = models.ImageField(null=True, blank=True)
    detail = models.TextField(null=True, blank=True)
    feature_path = models.CharField(max_length=500, null=True, blank=True)
    slug = models.SlugField(unique=True, blank=True, null=True)
    stock = models.IntegerField(default=0)
    seller = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_products')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = slugify(self.name)
        super(Product, self).save(*args, **kwargs)

    @property
    def ImageURL(self):
        try:
            return self.image.url
        except:
            return ''

    @property
    def average_rating(self):
        reviews = self.reviews.all()
        if not reviews:
            return 0
        total_rating = sum(review.rating for review in reviews)
        return round(total_rating / len(reviews), 1)

    @property
    def sentiment_counts(self):
        reviews = self.reviews.all()
        return {
            'POSITIVE': reviews.filter(sentiment='POSITIVE').count(),
            'NEGATIVE': reviews.filter(sentiment='NEGATIVE').count(),
            'NEUTRAL': reviews.filter(sentiment='NEUTRAL').count(),
            'TOTAL': reviews.count()
        }

# --- ORDER ---
class Order(models.Model):
    customer = models.ForeignKey(User, on_delete=models.SET_NULL, blank=True, null=True)
    date_order = models.DateTimeField(auto_now_add=True)
    complete = models.BooleanField(default=False)
    transaction_id = models.CharField(max_length=200, null=True)

    def __str__(self):
        return str(self.id)

    @property
    def get_cart_items(self):
        return sum(item.quantity for item in self.orderitem_set.all())

    @property
    def get_cart_total(self):
        return float(sum(item.get_total for item in self.orderitem_set.all()))

class OrderItem(models.Model):
    Product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.IntegerField(default=0)
    date_added = models.DateTimeField(auto_now_add=True)

    @property
    def get_total(self):
        return self.Product.price * self.quantity if self.Product else 0

# --- SHIPPING ---
class ShippingAddress(models.Model):
    customer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=200)
    state = models.CharField(max_length=200)
    mobile = models.CharField(max_length=10)
    date_added = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.address

# --- ĐƠN HÀNG ---
class DonHang(models.Model):
    PAYMENT_METHODS = (
        ('COD', 'Thanh toán khi nhận hàng'),
        ('VNPAY', 'VNPay'),
    )
    PAYMENT_STATUSES = (
        ('PENDING', 'Pending'),
        ('PAID', 'Paid'),
        ('FAILED', 'Failed'),
    )
    customer = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=100, null=True, blank=True)
    phone = models.CharField(max_length=20)
    country = models.CharField(max_length=100)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=10, choices=PAYMENT_METHODS)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUSES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    discount_applied = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    voucher = models.ForeignKey('Voucher', on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"DonHang #{self.id} - {self.full_name}"

    def get_original_total(self):
        return sum(item.get_total() for item in self.items.all()) + self.discount_applied

    def save(self, *args, **kwargs):
        if self.pk:
            old = DonHang.objects.get(pk=self.pk)
            if old.payment_status != self.payment_status:
                from app.models import Notification
                if self.payment_status == 'FAILED':
                    send_mail('Đơn hàng thất bại',
                              f'Đơn hàng #{self.id} của bạn đã thất bại.',
                              'no-reply@yourshop.com', [self.email], fail_silently=True)
                    if self.customer:
                        Notification.objects.create(
                            user=self.customer,
                            title="❌ Đơn hàng thất bại",
                            message=f"Đơn hàng #{self.id} của bạn đã thất bại.",
                            is_read=False
                        )
                elif self.payment_status == 'PAID':
                    send_mail('Thanh toán thành công',
                              f'Đơn hàng #{self.id} đã được thanh toán thành công.',
                              'no-reply@yourshop.com', [self.email], fail_silently=True)
                    if self.customer:
                        Notification.objects.create(
                            user=self.customer,
                            title="✅ Thanh toán thành công",
                            message=f"Đơn hàng #{self.id} đã được thanh toán thành công.",
                            is_read=False
                        )
        super().save(*args, **kwargs)

class DonHangItem(models.Model):
    don_hang = models.ForeignKey('DonHang', on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey('Product', on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.IntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    ten_san_pham = models.CharField(max_length=200, null=True, blank=True)

    def get_total(self):
        return self.quantity * self.price if self.quantity and self.price else 0

    def __str__(self):
        return f"{self.quantity} x {self.ten_san_pham or 'Unknown'} (DonHang {self.don_hang.id})"

@receiver(pre_save, sender=DonHangItem)
def set_ten_san_pham(sender, instance, **kwargs):
    instance.ten_san_pham = instance.product.name if instance.product else None

# --- VOUCHER ---
class Voucher(models.Model):
    code = models.CharField(max_length=50, unique=True)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    max_usage = models.IntegerField(default=1)
    used_count = models.IntegerField(default=0)

    def clean(self):
        if self.valid_until < self.valid_from:
            raise ValidationError("Ngày hết hạn phải sau ngày bắt đầu.")
        if self.discount_amount <= 0:
            raise ValidationError("Số tiền giảm giá phải lớn hơn 0.")
        if self.min_order_amount < 0:
            raise ValidationError("Tổng tiền đơn hàng không hợp lệ.")
        if self.max_usage <= 0:
            raise ValidationError("Số lượt dùng phải > 0.")

    def is_valid(self, order_total, user=None):
        now = timezone.now()
        user_usage = UserVoucher.objects.filter(user=user, voucher=self).first()
        used_by_user = user_usage.used_count if user_usage else 0

        return (
            self.is_active and
            self.valid_from <= now <= self.valid_until and
            self.used_count < self.max_usage and
            order_total >= self.min_order_amount and
            used_by_user < 1
        )

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if is_new:
            from app.models import Notification
            for user in User.objects.all():
                send_mail(
                    '🎉 Mã giảm giá mới từ cửa hàng!',
                    f'Chào bạn,\nChúng tôi vừa thêm mã giảm giá mới: {self.code} - Giảm {self.discount_amount}₫.',
                    'no-reply@yourshop.com',
                    [user.email],
                    fail_silently=True
                )
                Notification.objects.create(
                    user=user,
                    title="🎉 Mã giảm giá mới!",
                    message=f'🎁 Mã giảm giá mới: {self.code} - Giảm {self.discount_amount}₫',
                    is_read=False
                )

class UserVoucher(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_vouchers')
    voucher = models.ForeignKey('Voucher', on_delete=models.CASCADE)
    saved_at = models.DateTimeField(auto_now_add=True)
    used_count = models.IntegerField(default=0)

    class Meta:
        unique_together = ('user', 'voucher')

# --- OTHER MODELS ---
class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    sentiment = models.CharField(max_length=10, choices=[('POSITIVE', 'Tích cực'), ('NEGATIVE', 'Tiêu cực'), ('NEUTRAL', 'Trung tính')], null=True, blank=True)

class SearchHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='search_history')
    keyword = models.CharField(max_length=200)
    product = models.ForeignKey('Product', on_delete=models.SET_NULL, null=True, blank=True, related_name='search_history')
    searched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-searched_at']
        indexes = [
            models.Index(fields=['user', 'searched_at']),
            models.Index(fields=['keyword']),
        ]

class PasswordReset(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    reset_code = models.CharField(max_length=6)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()

    def is_expired(self):
        return timezone.now() > self.expires_at

class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} - {self.title}"
