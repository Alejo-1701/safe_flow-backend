from config.permissions import ScopingResidenteMixin, VehiculosPermiso
from config.views import IntegridadModelViewSet

from .models import Vehiculo
from .serializers import VehiculoSerializer


class VehiculoViewSet(ScopingResidenteMixin, IntegridadModelViewSet):
    serializer_class = VehiculoSerializer
    permission_classes = [VehiculosPermiso]
    campo_propietario = "doc_propietario_id"
    campo_propietario_escritura = "doc_propietario"

    def get_queryset(self):
        queryset = Vehiculo.objects.select_related('doc_propietario').all().order_by('placa')
        doc_propietario = self.request.query_params.get('doc_propietario')
        tipo = self.request.query_params.get('tipo')

        if doc_propietario:
            queryset = queryset.filter(doc_propietario=doc_propietario)
        if tipo:
            queryset = queryset.filter(tipo__iexact=tipo)

        return self.filtrar_por_rol(queryset)
