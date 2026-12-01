from django.db import IntegrityError
from rest_framework import status, viewsets
from rest_framework.response import Response
from .models import Vehiculo
from .serializers import VehiculoSerializer


class VehiculoViewSet(viewsets.ModelViewSet):
    serializer_class = VehiculoSerializer

    def get_queryset(self):
        queryset = Vehiculo.objects.select_related('doc_propietario').all().order_by('placa')
        doc_propietario = self.request.query_params.get('doc_propietario')
        tipo = self.request.query_params.get('tipo')

        if doc_propietario:
            queryset = queryset.filter(doc_propietario=doc_propietario)
        if tipo:
            queryset = queryset.filter(tipo__iexact=tipo)

        return queryset

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except IntegrityError:
            return Response(
                {"detail": "No se puede eliminar este vehículo porque tiene registros de acceso o visitas asociados."},
                status=status.HTTP_400_BAD_REQUEST
            )
