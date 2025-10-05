from django.contrib import admin
from django.urls import path, include
from app.views import dashboard
from django.conf.urls.static import static
from django.conf import settings
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

urlpatterns = [
    # Trang quản lý
    path('admin/', dashboard),
    path('admin-site/', admin.site.urls),

    # Website frontend
    path('', include('app.urls')),
]

# Đường dẫn media
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
