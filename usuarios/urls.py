from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import LoginView, PerfilViewSet, RegistroUsuarioView

router = DefaultRouter()
router.root_view_name = "usuarios-api-root"
router.register("perfiles", PerfilViewSet, basename="perfil")

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("registro/", RegistroUsuarioView.as_view(), name="registro-usuario"),
] + router.urls
