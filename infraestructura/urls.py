from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ApartamentoViewSet,
    AsambleaCopropietariosViewSet,
    ParqueaderoViewSet,
    PropietarioBuscarPersonaView,
    PropietarioAsignarResidenteView,
    PropietarioDesasignarResidenteView,
    PropietarioInquilinosView,
)

router = DefaultRouter()
router.root_view_name = "infraestructura-api-root"
router.register(r'apartamentos', ApartamentoViewSet, basename='apartamento')
router.register(r'parqueaderos', ParqueaderoViewSet, basename='parqueadero')
router.register(r'asambleas', AsambleaCopropietariosViewSet, basename='asambleacopropietarios')

urlpatterns = [
    path('propietario/buscar-persona/', PropietarioBuscarPersonaView.as_view(), name='propietario-buscar-persona'),
    path('propietario/asignar-residente/', PropietarioAsignarResidenteView.as_view(), name='propietario-asignar-residente'),
    path('propietario/desasignar-residente/', PropietarioDesasignarResidenteView.as_view(), name='propietario-desasignar-residente'),
    path('propietario/inquilinos/', PropietarioInquilinosView.as_view(), name='propietario-inquilinos'),
    path('', include(router.urls)),
]
