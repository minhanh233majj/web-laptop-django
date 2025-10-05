from .models import Notification

def unread_notification_count(request):
    if request.user.is_authenticated:
        count = Notification.objects.filter(user=request.user, is_read=False).count()
        latest = Notification.objects.filter(user=request.user).order_by('-created_at')[:5]
    else:
        count = 0
        latest = []
    print('>> Notification context:', count, latest)  # 🐞 Debug
    return {
        'notifications_unread_count': count,
        'notifications_latest': latest,
    }
