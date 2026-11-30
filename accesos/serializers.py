from django.utils import timezone
from rest_framework import serializers
from .models import Turno, RegistroAcceso


class TurnoSerializer(serializers.ModelSerializer):
    guardia_nombre = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Turno
        fields = [
            "id_turno",
            "fecha_turno",
            "hora_inicio",
            "hora_fin",
            "recaudo_fisico",
            "observaciones",
            "estado",
            "num_documento_guardia",
            "guardia_nombre",
        ]
        read_only_fields = ["id_turno"]

    def get_guardia_nombre(self, obj):
        if obj.num_documento_guardia:
            return f"{obj.num_documento_guardia.primer_nombre} {obj.num_documento_guardia.primer_apellido}"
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
            "celda_asignada",
            "fecha_entrada",
            "hora_entrada",
            "fecha_salida",
            "hora_salida",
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
        ahora = timezone.localtime()
        if instance.fecha_salida is None and "fecha_salida" not in validated_data:
            validated_data["fecha_salida"] = ahora.date()
        if instance.hora_salida is None and "hora_salida" not in validated_data:
            validated_data["hora_salida"] = ahora.time().replace(microsecond=0)
        return super().update(instance, validated_data)


class IngresoRequestSerializer(serializers.Serializer):
    placa = serializers.CharField(max_length=10)
    id_turno = serializers.IntegerField()


class IngresoResponseSerializer(serializers.Serializer):
    id_registro = serializers.IntegerField()
    celda_asignada = serializers.CharField()
    mensaje = serializers.CharField()