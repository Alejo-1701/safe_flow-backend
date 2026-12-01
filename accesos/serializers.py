from django.utils import timezone
from rest_framework import serializers

from infraestructura.models import Parqueadero

from .models import RegistroAcceso, Turno


class TurnoSerializer(serializers.ModelSerializer):
    guardia_nombre = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Turno
        fields = [
            "id_turno",
            "num_documento_guardia",
            "guardia_nombre",
            "fecha_turno",
            "hora_inicio",
            "hora_fin",
            "recaudo_fisico",
            "observaciones",
            "estado",
        ]
        read_only_fields = ["id_turno"]

    def get_guardia_nombre(self, obj):
        guardia = obj.num_documento_guardia
        if not guardia:
            return None
        persona = guardia.numero_documento if hasattr(guardia, "numero_documento") else guardia
        if hasattr(persona, "primer_nombre"):
            return f"{persona.primer_nombre} {persona.primer_apellido}"
        return None


class RegistroAccesoSerializer(serializers.ModelSerializer):
    vehiculo_detalle = serializers.SerializerMethodField(read_only=True)
    en_parqueadero = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = RegistroAcceso
        fields = [
            "id_registro",
            "placa",
            "vehiculo_detalle",
            "id_turno",
            "fecha_entrada",
            "hora_entrada",
            "fecha_salida",
            "hora_salida",
            "celda_asignada",
            "en_parqueadero",
        ]
        read_only_fields = ["id_registro", "fecha_entrada", "hora_entrada"]

    def get_vehiculo_detalle(self, obj):
        if obj.placa:
            return f"{obj.placa.clase_vehiculo} - {obj.placa.linea} ({obj.placa.color})"
        return None

    def get_en_parqueadero(self, obj):
        return obj.fecha_salida is None and obj.hora_salida is None

    def to_internal_value(self, data):
        mutable_data = data.copy() if hasattr(data, "copy") else dict(data)
        if "placa" in mutable_data and isinstance(mutable_data["placa"], str):
            mutable_data["placa"] = mutable_data["placa"].strip().upper()
        return super().to_internal_value(mutable_data)

    def create(self, validated_data):
        ahora = timezone.localtime()
        validated_data["fecha_entrada"] = ahora.date()
        validated_data["hora_entrada"] = ahora.time().replace(microsecond=0)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        solicita_cierre = "fecha_salida" in validated_data or "hora_salida" in validated_data
        if solicita_cierre:
            ahora = timezone.localtime()
            if validated_data.get("fecha_salida") is None:
                validated_data["fecha_salida"] = ahora.date()
            if validated_data.get("hora_salida") is None:
                validated_data["hora_salida"] = ahora.time().replace(microsecond=0)
        instancia = super().update(instance, validated_data)
        if solicita_cierre and instancia.celda_asignada_id:
            Parqueadero.objects.filter(pk=instancia.celda_asignada_id).update(
                estado="Disponible"
            )
        return instancia


class IngresoRequestSerializer(serializers.Serializer):
    placa = serializers.CharField(max_length=10)
    id_turno = serializers.IntegerField()


class IngresoResponseSerializer(serializers.Serializer):
    id_registro = serializers.IntegerField()
    celda_asignada = serializers.CharField()
    mensaje = serializers.CharField()
