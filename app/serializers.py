from rest_framework import serializers
from .models import (
    Product, Category, Order, OrderItem, DonHang, DonHangItem,
    Review, Voucher, UserVoucher, ShippingAddress
)
from django.contrib.auth.models import User

# Serializer cho User
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email']

# Serializer cho Category
class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

# Serializer cho Product
class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(many=True, read_only=True)
    average_rating = serializers.FloatField(read_only=True)
    sentiment_counts = serializers.DictField(read_only=True)
    seller = UserSerializer(read_only=True)

    class Meta:
        model = Product
        fields = '__all__'

# Serializer cho Review
class ReviewSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    class Meta:
        model = Review
        fields = '__all__'

# Serializer cho DonHang
class DonHangSerializer(serializers.ModelSerializer):
    customer = UserSerializer(read_only=True)
    items = serializers.StringRelatedField(many=True)

    class Meta:
        model = DonHang
        fields = '__all__'

# Serializer cho Order
class OrderSerializer(serializers.ModelSerializer):
    items = serializers.StringRelatedField(many=True)

    class Meta:
        model = Order
        fields = '__all__'

# Serializer cho Voucher
class VoucherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Voucher
        fields = '__all__'
