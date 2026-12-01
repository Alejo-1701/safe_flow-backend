from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from config.permissions import (
    AdministradorYGuardia,
    ScopingResidenteMixin,
    SolicitudesPermiso,
)
from config.views import IntegridadModelViewSet

from .models import Incidente, Solicitud
from .serializers import (
    CambiarEstadoRequestSerializer,
    IncidenteSerializer,
    SolicitudSerializer,
)


class IncidenteViewSet(IntegridadModelViewSet):
    queryset = Incidente.objects.all().order_by("id_incidente")
    serializer_class = IncidenteSerializer
    permission_classes = [AdministradorYGuardia]
    http_method_names = ["get", "post", "head", "options"]


class SolicitudViewSet(ScopingResidenteMixin, IntegridadModelViewSet):
    queryset = Solicitud.objects.all().order_by("id_solicitud")
    serializer_class = SolicitudSerializer
    permission_classes = [SolicitudesPermiso]
    http_method_names = ["get", "post", "patch", "head", "options"]
    campo_propietario = "doc_persona_id"
    campo_propietario_escritura = "doc_persona"

    def get_queryset(self):
        return self.filtrar_por_rol(
            super().get_queryset()
        )

    @extend_schema(
        request=CambiarEstadoRequestSerializer,
        responses={200: SolicitudSerializer},
        summary="Cambiar estado de solicitud",
        description="Actualiza únicamente el campo estado_solicitud.",
    )
    @action(detail=True, methods=["patch"], url_path="cambiar-estado")
    def cambiar_estado(self, request, pk=None):
        instancia = self.get_object()
        serializer = CambiarEstadoRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        instancia.estado_solicitud = serializer.validated_data["estado_solicitud"]
        instancia.save(update_fields=["estado_solicitud"])

        return Response(
            SolicitudSerializer(instancia).data,
            status=status.HTTP_200_OK,
        )
