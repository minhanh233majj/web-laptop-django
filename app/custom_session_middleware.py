from django.utils.deprecation import MiddlewareMixin

class SeparateSessionMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.path.startswith('/admin/'):
            request.session.cookie_name = 'admin_sessionid'
        else:
            request.session.cookie_name = 'user_sessionid'