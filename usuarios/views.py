from django.contrib.auth.hashers import check_password
from django.core.exceptions import ObjectDoesNotExist
from django.http import Http404
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from config.permissions import ALIAS_ROLES, SoloAdministrador

from .models import Perfil
from .registro import registrar_usuario
from .serializers import (
    LoginRequestSerializer,
    LoginResponseSerializer,
    PerfilSerializer,
    RegistroUsuarioRespuestaSerializer,
    RegistroUsuarioSerializer,
)
from .services import PerfilService


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=LoginRequestSerializer,
        responses={
            200: LoginResponseSerializer,
            400: None,
            401: None,
            403: None,
        },
        summary="Iniciar sesión",
        description="Valida Perfil, emite tokens JWT y retorna datos básicos del usuario.",
    )
    def post(self, request):
        serializer = LoginRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        num_documento = serializer.validated_data["num_documento"].strip()
        contrasenia = serializer.validated_data["contrasenia"]

        perfil = Perfil.objects.select_related(
            "doc_persona__id_rol", "doc_persona__residente__id_apartamento"
        ).filter(doc_persona_id=num_documento).first()
        if perfil is None or not check_password(contrasenia, perfil.contrasenia):
            return Response(
                {"detail": "Credenciales inválidas."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if perfil.estado_perfil is not True:
            return Response(
                {"detail": "El perfil está inactivo."},
                status=status.HTTP_403_FORBIDDEN,
            )

        persona = perfil.doc_persona
        nombre_completo = " ".join(
            parte
            for parte in [
                persona.primer_nombre,
                persona.segundo_nombre,
                persona.primer_apellido,
                persona.segundo_apellido,
            ]
            if parte
        )
        rol = persona.id_rol.nombre_rol if persona.id_rol_id else ""
        rol_normalizado = ALIAS_ROLES.get(rol, rol)
        residencia = residencia_de(persona)

        refresh = RefreshToken()
        refresh["user_id"] = str(perfil.doc_persona_id)
        refresh["num_documento"] = perfil.doc_persona_id
        refresh["rol"] = rol
        refresh["rol_normalizado"] = rol_normalizado

        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "num_documento": perfil.doc_persona_id,
                "nombre_completo": nombre_completo,
                "rol": rol,
                "rol_normalizado": rol_normalizado,
                "es_residente": residencia is not None,
                "residencia": residencia,
            },
            status=status.HTTP_200_OK,
        )


def residencia_de(persona):
    """Apartamento donde vive la persona (fila en `residente`), o None.

    Un propietario que vive en uno de sus apartamentos tiene esa fila además
    de su rol `Propietario`; así se representa el rol doble sin cambiar el
    esquema.
    """
    try:
        apartamento = persona.residente.id_apartamento
    except ObjectDoesNotExist:
        return None
    return {
        "id_apartamento": apartamento.id_apartamento,
        "torre": apartamento.torre,
        "numero_apto": apartamento.numero_apto,
    }


class RegistroUsuarioView(APIView):
    """Registra persona, acceso, contacto y rol en una sola transacción."""

    permission_classes = [SoloAdministrador]

    @extend_schema(
        request=RegistroUsuarioSerializer,
        responses={201: RegistroUsuarioRespuestaSerializer, 400: None, 403: None},
        summary="Registrar usuario",
        description=(
            "Crea un vigilante, propietario, residente o administrador con su perfil de acceso. "
            "Un propietario puede marcar en cuál de sus apartamentos vive: queda también como residente."
        ),
    )
    def post(self, request):
        serializer = RegistroUsuarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(registrar_usuario(serializer.validated_data), status=status.HTTP_201_CREATED)


class PerfilRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        from django.contrib.auth import get_user_model

        try:
            return super().validate(attrs)
        except get_user_model().DoesNotExist:
            refresh = self.token_class(attrs["refresh"])
            data = {"access": str(refresh.access_token)}
            from rest_framework_simplejwt.settings import api_settings

            if api_settings.ROTATE_REFRESH_TOKENS:
                if api_settings.BLACKLIST_AFTER_ROTATION:
                    try:
                        refresh.blacklist()
                    except AttributeError:
                        pass
                refresh.set_jti()
                refresh.set_exp()
                refresh.set_iat()
                refresh.outstand()
                data["refresh"] = str(refresh)
            return data


class PerfilTokenRefreshView(TokenRefreshView):
    permission_classes = [AllowAny]
    serializer_class = PerfilRefreshSerializer


class PerfilViewSet(viewsets.ModelViewSet):
    serializer_class = PerfilSerializer
    permission_classes = [SoloAdministrador]

    def get_queryset(self):
        return PerfilService.listar()

    def get_object(self):
        obj = PerfilService.obtener(self.kwargs["pk"])
        if obj is None:
            raise Http404
        self.check_object_permissions(self.request, obj)
        return obj

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        objeto = PerfilService.crear(serializer.validated_data)
        return Response(self.get_serializer(objeto).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instancia = self.get_object()
        serializer = self.get_serializer(instancia, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        objeto = PerfilService.actualizar(instancia, serializer.validated_data)
        return Response(self.get_serializer(objeto).data, status=status.HTTP_200_OK)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        PerfilService.eliminar(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["get"], url_path="activos")
    def activos(self, request):
        queryset = PerfilService.listar_activos()
        return Response(self.get_serializer(queryset, many=True).data)
