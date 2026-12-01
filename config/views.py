from django.db import IntegrityError
from rest_framework import viewsets

try:
    from rest_framework.exceptions import Conflict
except ImportError:
    from rest_framework.exceptions import APIException
    from rest_framework.status import HTTP_409_CONFLICT

    class Conflict(APIException):
        status_code = HTTP_409_CONFLICT
        default_detail = "Conflicto de integridad de datos."
        default_code = "conflict"


class IntegridadModelViewSet(viewsets.ModelViewSet):
    def perform_destroy(self, instance):
        try:
            instance.delete()
        except IntegrityError as error:
            raise Conflict(
                "No se puede eliminar el registro porque tiene datos asociados."
            ) from error
