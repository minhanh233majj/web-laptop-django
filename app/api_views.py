from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.core.mail import send_mail
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework.permissions import AllowAny
from rest_framework import generics
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import RefreshToken

from .models import (
    Product, Category, Review, DonHang, Order, OrderItem, Voucher, DonHangItem
)
from .serializers import (
    ProductSerializer, CategorySerializer, ReviewSerializer,
    DonHangSerializer, OrderSerializer, VoucherSerializer
)


# ✅ API cho sản phẩm
class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [permissions.AllowAny]


# ✅ API cho danh mục
class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]


# ✅ API cho đánh giá
class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


# ✅ API cho đơn hàng
class DonHangViewSet(viewsets.ModelViewSet):
    queryset = DonHang.objects.all()
    serializer_class = DonHangSerializer

    def perform_create(self, serializer):
        serializer.save(customer=self.request.user)


# ✅ API cho giỏ hàng (Order)
class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [permissions.AllowAny]

    # ✅ Thêm sản phẩm vào giỏ
    @action(detail=True, methods=['post'])
    def add_to_cart(self, request, pk=None):
        try:
            order = self.get_object()
            if order.complete:
                return Response(
                    {"error": "Giỏ hàng này đã thanh toán. Hãy tạo giỏ mới."},
                    status=400
                )

            product_id = request.data.get('product_id')
            quantity = int(request.data.get('quantity', 1))
            product = Product.objects.get(id=product_id)

            order_item, created = OrderItem.objects.get_or_create(
                order=order,
                Product=product,
                defaults={'quantity': quantity}
            )
            if not created:
                order_item.quantity += quantity
            order_item.save()

            return Response({"message": "✅ Sản phẩm đã được thêm vào giỏ hàng."})
        except Product.DoesNotExist:
            return Response({"error": "❌ Sản phẩm không tồn tại."}, status=404)
        except Exception as e:
            return Response({"error": f"❌ Lỗi: {str(e)}"}, status=400)

    # ✅ Hiển thị giỏ hàng
    @action(detail=True, methods=['get'])
    def cart_items(self, request, pk=None):
        try:
            order = self.get_object()
            items = order.orderitem_set.all()
            data = [{
                "id": item.id,
                "product": {
                    "id": item.Product.id,
                    "name": item.Product.name,
                    "image": item.Product.ImageURL,
                    "price": item.Product.price
                },
                "quantity": item.quantity,
                "total": item.get_total
            } for item in items]

            return Response({
                "items": data,
                "cart_total": order.get_cart_total,
                "cart_items": order.get_cart_items
            })
        except Exception as e:
            return Response({"error": str(e)}, status=400)

    # ✅ Tăng/giảm số lượng
    @action(detail=True, methods=['post'])
    def update_quantity(self, request, pk=None):
        try:
            order = self.get_object()
            if order.complete:
                return Response({"error": "Giỏ hàng này đã thanh toán. Hãy tạo giỏ mới."}, status=400)

            product_id = request.data.get('product_id')
            action_type = request.data.get('action')

            item = order.orderitem_set.filter(Product__id=product_id).first()
            if not item:
                return Response({"error": "❌ Sản phẩm không có trong giỏ."}, status=404)

            if action_type == 'increase':
                item.quantity += 1
            elif action_type == 'decrease':
                if item.quantity > 1:
                    item.quantity -= 1
                else:
                    item.delete()
                    return Response({"message": "🗑️ Đã xóa sản phẩm khỏi giỏ."})
            item.save()
            return Response({"message": "✅ Số lượng đã được cập nhật."})
        except Exception as e:
            return Response({"error": f"❌ Lỗi: {str(e)}"}, status=400)

    # ✅ Thanh toán và gửi email
    @action(detail=True, methods=['post'])
    def checkout_with_info(self, request, pk=None):
        try:
            order = self.get_object()
            if order.complete:
                return Response({"error": "Đơn hàng đã thanh toán."}, status=400)

            # Lấy thông tin người dùng
            full_name = request.data.get('full_name')
            email = request.data.get('email')
            address = request.data.get('address')
            phone = request.data.get('phone')

            # Tạo DonHang
            don_hang = DonHang.objects.create(
                customer=order.customer,
                full_name=full_name,
                email=email,
                address=address,
                phone=phone,
                total_amount=order.get_cart_total
            )

            # Copy các item sang DonHangItem
            for item in order.orderitem_set.all():
                DonHangItem.objects.create(
                    don_hang=don_hang,
                    product=item.Product,
                    quantity=item.quantity,
                    price=item.Product.price
                )

            # Đánh dấu order complete
            order.complete = True
            order.save()

            # Gửi email xác nhận
            send_mail(
                subject=f"Xác nhận đơn hàng #{don_hang.id}",
                message=f"Chào {full_name},\nBạn đã đặt hàng thành công. Tổng tiền: {don_hang.total_amount} VNĐ.",
                from_email="shop@example.com",
                recipient_list=[email],
                fail_silently=False
            )

            # Tạo giỏ hàng mới
            new_order = Order.objects.create(customer=request.user, complete=False)

            return Response({
                "message": "✅ Thanh toán và gửi email thành công.",
                "new_order_id": new_order.id
            })
        except Exception as e:
            return Response({"error": f"❌ Lỗi: {str(e)}"}, status=400)

    # ✅ API tạo giỏ hàng mới
    @action(detail=False, methods=['post'])
    def create_cart(self, request):
        try:
            customer = request.user if request.user.is_authenticated else None
            new_order = Order.objects.create(customer=customer, complete=False)
            return Response(
                {"order_id": new_order.id, "message": "✅ Giỏ hàng mới đã được tạo."},
                status=201
            )
        except Exception as e:
            return Response({"error": f"❌ Lỗi: {str(e)}"}, status=400)


# ✅ API cho Voucher
class VoucherViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Voucher.objects.filter(is_active=True)
    serializer_class = VoucherSerializer
    permission_classes = [permissions.AllowAny]
