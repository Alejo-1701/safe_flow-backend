from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AdministradorViewSet,
    EmpresaVigilanciaViewSet,
    GuardiaSeguridadViewSet,
    PersonaCorreoViewSet,
    PersonaTelefonoViewSet,
    PersonaViewSet,
    ResidenteViewSet,
    RolViewSet,
)

router = DefaultRouter()
router.root_view_name = "personas-api-root"
router.register("roles", RolViewSet, basename="rol")
router.register("empresas", EmpresaVigilanciaViewSet, basename="empresavigilancia")
router.register("personas", PersonaViewSet, basename="persona")
router.register("administradores", AdministradorViewSet, basename="administrador")
router.register("guardias", GuardiaSeguridadViewSet, basename="guardiasseguridad")
router.register("residentes", ResidenteViewSet, basename="residente")

urlpatterns = [
    path(
        "telefonos/",
        PersonaTelefonoViewSet.as_view({"get": "list", "post": "create"}),
        name="personatelefono-list",
    ),
    path(
        "telefonos/por-persona/<str:doc_persona>/",
        PersonaTelefonoViewSet.as_view({"get": "por_persona"}),
        name="personatelefono-por-persona",
    ),
    path(
        "telefonos/<str:doc_persona>/<str:telefono>/",
        PersonaTelefonoViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="personatelefono-detail",
    ),
    path(
        "correos/",
        PersonaCorreoViewSet.as_view({"get": "list", "post": "create"}),
        name="personacorreo-list",
    ),
    path(
        "correos/por-persona/<str:doc_persona>/",
        PersonaCorreoViewSet.as_view({"get": "por_persona"}),
        name="personacorreo-por-persona",
    ),
    path(
        "correos/<str:doc_persona>/<str:email>/",
        PersonaCorreoViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="personacorreo-detail",
    ),
] + router.urls
