from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.views.static import serve


@login_required
def media(request, path):
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response["Content-Security-Policy"] = "sandbox"  # stops uploaded HTML running scripts
    return response


urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),  # login/logout
    path('', include('chat.urls')),
    re_path(r'^media/(?P<path>.*)$', media),
]