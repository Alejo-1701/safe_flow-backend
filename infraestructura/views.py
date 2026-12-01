from config.views import IntegridadModelViewSet

from .models import Apartamento, AsambleaCopropietarios, Parqueadero
from .serializers import (
    ApartamentoSerializer,
    AsambleaCopropietariosSerializer,
    ParqueaderoSerializer,
)


class ApartamentoViewSet(IntegridadModelViewSet):
    serializer_class = ApartamentoSerializer

    def get_queryset(self):
        queryset = (
            Apartamento.objects.select_related("doc_propietario")
            .all()
            .order_by("torre", "numero_apto")
        )
        torre = self.request.query_params.get("torre")
        doc_propietario = self.request.query_params.get("doc_propietario")

        if torre:
            queryset = queryset.filter(torre__iexact=torre)
        if doc_propietario:
            queryset = queryset.filter(doc_propietario=doc_propietario)

        return queryset


class ParqueaderoViewSet(IntegridadModelViewSet):
    serializer_class = ParqueaderoSerializer

    def get_queryset(self):
        queryset = (
            Parqueadero.objects.select_related("id_apto_asignado")
            .all()
            .order_by("id_parqueadero")
        )
        estado = self.request.query_params.get("estado")
        tipo_celda = self.request.query_params.get("tipo_celda")

        if estado:
            queryset = queryset.filter(estado__iexact=estado)
        if tipo_celda:
            queryset = queryset.filter(tipo_celda__iexact=tipo_celda)

        return queryset


class AsambleaCopropietariosViewSet(IntegridadModelViewSet):
    queryset = AsambleaCopropietarios.objects.all().order_by("id_asamblea")
    serializer_class = AsambleaCopropietariosSerializer
