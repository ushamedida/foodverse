"""
FOODVERSE Root URL Configuration
Cleanly separates customer-facing web views, staff dashboard, and REST APIs (/api/v1/).
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    # Customer Web Pages
    path('', include('apps.core.urls')),
    path('account/', include('apps.accounts.urls')),
    path('menu/', include('apps.menu.urls')),
    path('orders/', include('apps.orders.urls')),
    path('discovery/', include('apps.discovery.urls')),
    path('experience/', include('apps.experience.urls')),
    path('dine/', include('apps.dining.urls')),
    path('loyalty/', include('apps.loyalty.urls')),
    # Staff Order-Processing Screen
    path('staff/', include('apps.staff.urls')),
    # Versioned REST API (reusable by future Android app)
    path('api/v1/core/', include('apps.core.api_urls')),
    path('api/v1/auth/', include('apps.accounts.api_urls')),
    path('api/v1/menu/', include('apps.menu.api_urls')),
    path('api/v1/orders/', include('apps.orders.api_urls')),
    path('api/v1/discovery/', include('apps.discovery.api_urls')),
    path('api/v1/experience/', include('apps.experience.api_urls')),
    path('api/v1/dining/', include('apps.dining.api_urls')),
    path('api/v1/loyalty/', include('apps.loyalty.api_urls')),
    path('api/v1/staff/', include('apps.staff.api_urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
elif getattr(settings, 'SERVE_MEDIA', False):
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]

admin.site.site_header = 'FOODVERSE Administration'
admin.site.site_title = 'FOODVERSE Admin'
admin.site.index_title = 'Single-Restaurant Smart Platform'
