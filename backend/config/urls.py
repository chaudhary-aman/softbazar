"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.core.cache import cache
from django.http import JsonResponse
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

def health_check(request):
    try:
        cache.set("health_check", "ok", 30)
        return JsonResponse({
            "status": "ok",
            "cache": cache.get("health_check")
        })
    except Exception as e:
        return JsonResponse({
            "status": "error",
            "error": str(e)
        }, status=500)
urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/accounts/',include('accounts.urls')),
    path('api/products/',include('products.urls')),
    path('api/carts/',include('cart.urls')),
    path('api/orders/',include('orders.urls')),
    path('api/ai/',include('AI.urls')),
    path("health/", health_check),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),

path(
    'api/docs/',
    SpectacularSwaggerView.as_view(url_name='schema'),
    name='swagger-ui',
),
]
if settings.DEBUG:
    urlpatterns+=static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
