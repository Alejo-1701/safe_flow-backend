from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import (
    RESIDENTE,
    InfraestructuraLectura,
    SoloAdministrador,
    obtener_rol,
)
from config.views import IntegridadModelViewSet

from personas.models import Persona, PersonaCorreo, PersonaTelefono, Residente, Rol
from .models import Apartamento, AsambleaCopropietarios, Parqueadero
from .serializers import (
    ApartamentoSerializer,
    AsambleaCopropietariosSerializer,
    ParqueaderoSerializer,
)


def _doc_residente(request):
    return getattr(request.user, "doc_persona_id", None)


class ApartamentoViewSet(IntegridadModelViewSet):
    serializer_class = ApartamentoSerializer
    permission_classes = [InfraestructuraLectura]

    def get_queryset(self):
        queryset = (
            Apartamento.objects.select_related("doc_propietario")
            .prefetch_related("residentes__numero_documento")
            .all()
            .order_by("torre", "numero_apto")
        )
        torre = self.request.query_params.get("torre")
        doc_propietario = self.request.query_params.get("doc_propietario")

        if torre:
            queryset = queryset.filter(torre__iexact=torre)
        if doc_propietario:
            queryset = queryset.filter(doc_propietario=doc_propietario)

        if obtener_rol(self.request.user) == RESIDENTE:
            doc = _doc_residente(self.request)
            queryset = queryset.filter(
                Q(doc_propietario_id=doc)
                | Q(residentes__numero_documento_id=doc)
            ).distinct()

        return queryset


class ParqueaderoViewSet(IntegridadModelViewSet):
    serializer_class = ParqueaderoSerializer
    permission_classes = [InfraestructuraLectura]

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

        if obtener_rol(self.request.user) == RESIDENTE:
            doc = _doc_residente(self.request)
            queryset = queryset.filter(
                Q(id_apto_asignado__doc_propietario_id=doc)
                | Q(id_apto_asignado__residentes__numero_documento_id=doc)
            ).distinct()

        return queryset


class AsambleaCopropietariosViewSet(IntegridadModelViewSet):
    queryset = AsambleaCopropietarios.objects.all().order_by("id_asamblea")
    serializer_class = AsambleaCopropietariosSerializer
    permission_classes = [SoloAdministrador]


def _es_propietario(request):
    persona = getattr(request.user, "doc_persona", None)
    rol = getattr(getattr(persona, "id_rol", None), "nombre_rol", None)
    return rol == "Propietario"


class PropietarioBaseView(APIView):
    def _check_propietario(self, request):
        if not request.user or not request.user.is_authenticated:
            return Response({"detail": "No autenticado."}, status=status.HTTP_401_UNAUTHORIZED)
        if not _es_propietario(request):
            return Response({"detail": "No autorizado."}, status=status.HTTP_403_FORBIDDEN)
        return None

    def _prop_apto_ids(self, request):
        doc = request.user.doc_persona_id
        return set(Apartamento.objects.filter(doc_propietario_id=doc).values_list("id_apartamento", flat=True))


class PropietarioBuscarPersonaView(PropietarioBaseView):
    def get(self, request):
        denied = self._check_propietario(request)
        if denied:
            return denied
        num = (request.query_params.get("num_documento") or "").strip()
        if not num:
            return Response({"detail": "num_documento es requerido."}, status=400)
        persona = Persona.objects.select_related("id_rol").filter(num_documento=num).first()
        if not persona:
            return Response({"detail": "Persona no encontrada."}, status=404)
        tel = PersonaTelefono.objects.filter(doc_persona_id=num).values_list("telefono", flat=True).first()
        correo = PersonaCorreo.objects.filter(doc_persona_id=num).values_list("email", flat=True).first()
        nombre = " ".join([x for x in [persona.primer_nombre, persona.segundo_nombre, persona.primer_apellido, persona.segundo_apellido] if x]).strip()
        residente = Residente.objects.filter(numero_documento_id=num).select_related("id_apartamento").first()
        return Response({
            "num_documento": persona.num_documento,
            "nombre_completo": nombre,
            "telefono": tel,
            "correo": correo,
            "rol": getattr(persona.id_rol, "nombre_rol", None),
            "residente_en_apartamento": residente.id_apartamento_id if residente else None,
        })


class PropietarioAsignarResidenteView(PropietarioBaseView):
    def post(self, request):
        denied = self._check_propietario(request)
        if denied:
            return denied
        num = (request.data.get("num_documento") or "").strip()
        id_apartamento = request.data.get("id_apartamento")
        if not num or not id_apartamento:
            return Response({"detail": "num_documento e id_apartamento son requeridos."}, status=400)
        if int(id_apartamento) not in self._prop_apto_ids(request):
            return Response({"detail": "No puede asignar residentes en un apartamento que no es suyo."}, status=403)
        persona = Persona.objects.filter(num_documento=num).first()
        if not persona:
            return Response({"detail": "Persona no encontrada."}, status=404)
        rol_residente = Rol.objects.filter(nombre_rol="Residente").first()
        if not rol_residente:
            return Response({"detail": "Rol Residente no existe."}, status=400)
        if persona.id_rol_id != rol_residente.id_rol:
            persona.id_rol = rol_residente
            persona.save(update_fields=["id_rol"])
        obj, _ = Residente.objects.update_or_create(
            numero_documento_id=num,
            defaults={"id_apartamento_id": int(id_apartamento)},
        )
        return Response({"ok": True, "num_documento": num, "id_apartamento": obj.id_apartamento_id})


class PropietarioDesasignarResidenteView(PropietarioBaseView):
    def post(self, request):
        denied = self._check_propietario(request)
        if denied:
            return denied
        num = (request.data.get("num_documento") or "").strip()
        id_apartamento = request.data.get("id_apartamento")
        if not num or not id_apartamento:
            return Response({"detail": "num_documento e id_apartamento son requeridos."}, status=400)
        if int(id_apartamento) not in self._prop_apto_ids(request):
            return Response({"detail": "No puede modificar un apartamento que no es suyo."}, status=403)
        res = Residente.objects.filter(numero_documento_id=num, id_apartamento_id=int(id_apartamento)).first()
        if not res:
            return Response({"detail": "Residente no asignado a este apartamento."}, status=404)
        res.delete()
        return Response(status=204)


class PropietarioInquilinosView(PropietarioBaseView):
    def get(self, request):
        denied = self._check_propietario(request)
        if denied:
            return denied
        apto_ids = list(self._prop_apto_ids(request))
        residentes = (
            Residente.objects.select_related("numero_documento", "id_apartamento")
            .filter(id_apartamento_id__in=apto_ids)
            .order_by("id_apartamento__torre", "id_apartamento__numero_apto", "numero_documento__primer_apellido")
        )
        data = []
        for r in residentes:
            p = r.numero_documento
            nombre = " ".join([x for x in [p.primer_nombre, p.segundo_nombre, p.primer_apellido, p.segundo_apellido] if x]).strip()
            tel = PersonaTelefono.objects.filter(doc_persona_id=p.num_documento).values_list("telefono", flat=True).first()
            correo = PersonaCorreo.objects.filter(doc_persona_id=p.num_documento).values_list("email", flat=True).first()
            apto = r.id_apartamento
            data.append({
                "num_documento": p.num_documento,
                "nombre_completo": nombre,
                "telefono": tel,
                "correo": correo,
                "id_apartamento": apto.id_apartamento,
                "torre": apto.torre,
                "numero_apto": apto.numero_apto,
                "unidad": f"Torre {apto.torre} - {apto.numero_apto}",
            })
        return Response(data)

