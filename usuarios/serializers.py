from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator
from rest_framework import serializers

from infraestructura.models import Apartamento
from infraestructura.serializers import validar_ubicacion
from personas.models import EmpresaVigilancia, Persona

from . import registro
from .models import Perfil


class PerfilSerializer(serializers.ModelSerializer):
    class Meta:
        model = Perfil
        fields = ["doc_persona", "contrasenia", "estado_perfil"]
        extra_kwargs = {"contrasenia": {"write_only": True}}

    def validate_contrasenia(self, value):
        validate_password(value)
        return value


class LoginRequestSerializer(serializers.Serializer):
    num_documento = serializers.CharField(max_length=10)
    contrasenia = serializers.CharField(write_only=True, max_length=255)


class ResidenciaSerializer(serializers.Serializer):
    id_apartamento = serializers.IntegerField(read_only=True)
    torre = serializers.CharField(read_only=True)
    numero_apto = serializers.CharField(read_only=True)


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)
    num_documento = serializers.CharField(read_only=True)
    nombre_completo = serializers.CharField(read_only=True)
    rol = serializers.CharField(read_only=True)
    rol_normalizado = serializers.CharField(read_only=True)
    es_residente = serializers.BooleanField(read_only=True)
    residencia = ResidenciaSerializer(read_only=True, allow_null=True)


# ---------------------------------------------------------------------------
# Registro de usuarios (POST /api/usuarios/registro/)
# ---------------------------------------------------------------------------

MAX_APARTAMENTOS_REGISTRO = 20


class ApartamentoRegistroSerializer(serializers.Serializer):
    torre = serializers.CharField(max_length=10)
    numero_apto = serializers.CharField(max_length=10)
    reside = serializers.BooleanField(default=False)


class RegistroUsuarioSerializer(serializers.Serializer):
    ROLES = (
        (registro.GUARDA, "Vigilante"),
        (registro.PROPIETARIO, "Propietario"),
        (registro.RESIDENTE, "Residente"),
        (registro.ADMINISTRADOR, "Administrador"),
    )
    TIPOS_DOCUMENTO = (("CC", "Cédula"), ("TI", "Tarjeta de identidad"), ("CE", "Cédula de extranjería"), ("PP", "Pasaporte"))

    rol = serializers.ChoiceField(choices=ROLES)
    num_documento = serializers.CharField(
        max_length=10,
        validators=[RegexValidator(r"^\d{5,10}$", "El documento debe tener entre 5 y 10 dígitos.")],
    )
    tipo_documento = serializers.ChoiceField(choices=TIPOS_DOCUMENTO, default="CC")
    primer_nombre = serializers.CharField(max_length=50)
    segundo_nombre = serializers.CharField(max_length=50, required=False, allow_blank=True)
    primer_apellido = serializers.CharField(max_length=50)
    segundo_apellido = serializers.CharField(max_length=50)
    telefono = serializers.CharField(
        max_length=15,
        required=False,
        allow_blank=True,
        validators=[RegexValidator(r"^\+?\d{7,14}$", "Teléfono inválido: use solo dígitos (7 a 14).")],
    )
    email = serializers.EmailField(max_length=250, required=False, allow_blank=True)
    contrasenia = serializers.CharField(write_only=True, max_length=128)

    # Según el rol
    nit_empresa = serializers.CharField(max_length=20, required=False, allow_blank=True)
    id_apartamento = serializers.IntegerField(required=False)
    apartamentos = ApartamentoRegistroSerializer(many=True, required=False)

    def validate_num_documento(self, value):
        value = value.strip()
        if Persona.objects.filter(num_documento=value).exists():
            raise serializers.ValidationError("Ya existe una persona registrada con este documento.")
        return value

    def validate_contrasenia(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        for campo in ("primer_nombre", "segundo_nombre", "primer_apellido", "segundo_apellido", "telefono", "email"):
            if campo in attrs:
                attrs[campo] = attrs[campo].strip()

        rol = attrs["rol"]
        rol_db = registro.buscar_rol(rol)
        if rol_db is None:
            raise serializers.ValidationError({"rol": f"El rol {rol.lower()} no existe en la base de datos."})
        attrs["rol_db"] = rol_db

        if rol == registro.GUARDA:
            nit = (attrs.get("nit_empresa") or "").strip()
            empresa = EmpresaVigilancia.objects.filter(nit=nit).first() if nit else None
            if empresa is None:
                raise serializers.ValidationError({"nit_empresa": "Seleccione la empresa de vigilancia."})
            attrs["empresa"] = empresa

        elif rol == registro.RESIDENTE:
            apto = Apartamento.objects.filter(pk=attrs.get("id_apartamento")).first() if attrs.get("id_apartamento") else None
            if apto is None:
                raise serializers.ValidationError({"id_apartamento": "Seleccione el apartamento donde vive."})
            attrs["apartamento"] = apto

        elif rol == registro.PROPIETARIO:
            attrs["apartamentos"] = self._validar_apartamentos(attrs.get("apartamentos") or [])

        return attrs

    def _validar_apartamentos(self, items):
        if not items:
            raise serializers.ValidationError({"apartamentos": "Agregue al menos un apartamento del que sea dueño."})
        if len(items) > MAX_APARTAMENTOS_REGISTRO:
            raise serializers.ValidationError(
                {"apartamentos": f"Máximo {MAX_APARTAMENTOS_REGISTRO} apartamentos por registro."}
            )
        if sum(1 for item in items if item.get("reside")) > 1:
            raise serializers.ValidationError({"apartamentos": "Solo puede vivir en uno de sus apartamentos."})

        vistos, resultado = set(), []
        for indice, item in enumerate(items, start=1):
            try:
                torre, numero = validar_ubicacion(item["torre"], item["numero_apto"])
            except serializers.ValidationError as error:
                raise serializers.ValidationError({"apartamentos": f"Apartamento {indice}: {_primer_mensaje(error)}"})
            clave = (torre.upper(), numero)
            if clave in vistos:
                raise serializers.ValidationError(
                    {"apartamentos": f"El apartamento {numero} de la Torre {torre} está repetido."}
                )
            vistos.add(clave)
            existente = Apartamento.objects.filter(torre__iexact=torre, numero_apto=numero).first()
            resultado.append({**item, "torre": torre, "numero_apto": numero, "existente": existente})
        return resultado


def _primer_mensaje(error):
    detalle = error.detail
    if isinstance(detalle, dict):
        detalle = next(iter(detalle.values()))
    if isinstance(detalle, list):
        detalle = detalle[0]
    return str(detalle)


class RegistroUsuarioRespuestaSerializer(serializers.Serializer):
    num_documento = serializers.CharField()
    nombre_completo = serializers.CharField()
    rol = serializers.CharField()
    apartamentos = serializers.ListField(child=serializers.DictField())
    reside_en = serializers.DictField(allow_null=True)
