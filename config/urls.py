from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

from usuarios.views import PerfilTokenRefreshView

urlpatterns = [
    path(
        'api/schema/',
        SpectacularAPIView.as_view(permission_classes=[AllowAny]),
        name='schema',
    ),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema', permission_classes=[AllowAny]),
        name='swagger-ui',
    ),
    path('api/token/refresh/', PerfilTokenRefreshView.as_view(), name='token_refresh'),
    path('api/', include('vehiculos.urls')),
    path('api/infraestructura/', include('infraestructura.urls')),
    path('api/comun/', include('comun.urls')),
    path('api/usuarios/', include('usuarios.urls')),
    path('api/personas/', include('personas.urls')),
    path('api/accesos/', include('accesos.urls')),
    path('api/visitas/', include('visitas.urls')),
    path('api/financiero/', include('financiero.urls')),
    path('api/novedades/', include('novedades.urls')),
]
