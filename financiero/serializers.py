from django.utils import timezone
from rest_framework import serializers

from .models import Pago, Recaudo, Tarifa


class TarifaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tarifa
        fields = ["id_tarifa", "tipo_vehiculo", "valor_minuto", "id_asamblea"]
        read_only_fields = ["id_tarifa"]


class PagoSerializer(serializers.ModelSerializer):
    fecha_caja = serializers.DateField(required=False)
    hora_caja = serializers.TimeField(required=False)
    placa = serializers.CharField(source="id_registro.placa_id", read_only=True)
    tipo_vehiculo = serializers.CharField(
        source="id_registro.placa.tipo", read_only=True
    )
    vehiculo_detalle = serializers.SerializerMethodField(read_only=True)
    fecha_entrada = serializers.DateField(
        source="id_registro.fecha_entrada", read_only=True
    )
    hora_entrada = serializers.TimeField(
        source="id_registro.hora_entrada", read_only=True
    )
    hora_salida = serializers.TimeField(
        source="id_registro.hora_salida", read_only=True, allow_null=True
    )

    class Meta:
        model = Pago
        fields = [
            "id_pago",
            "metodo_pago",
            "fecha_caja",
            "hora_caja",
            "monto_total",
            "id_registro",
            "id_turno",
            "placa",
            "tipo_vehiculo",
            "vehiculo_detalle",
            "fecha_entrada",
            "hora_entrada",
            "hora_salida",
        ]
        read_only_fields = ["id_pago"]

    def get_vehiculo_detalle(self, obj):
        vehiculo = getattr(obj.id_registro, "placa", None)
        if vehiculo is None:
            return None
        return f"{vehiculo.clase_vehiculo} - {vehiculo.linea} ({vehiculo.color})"

    def to_internal_value(self, data):
        mutable_data = data.copy() if hasattr(data, "copy") else dict(data)
        for campo in ("fecha_caja", "hora_caja"):
            if campo in mutable_data and mutable_data[campo] in (None, ""):
                del mutable_data[campo]
        return super().to_internal_value(mutable_data)

    def validate(self, attrs):
        attrs.setdefault("fecha_caja", timezone.localdate())
        attrs.setdefault(
            "hora_caja",
            timezone.localtime().time().replace(microsecond=0),
        )
        return attrs


class RecaudoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recaudo
        fields = [
            "numero_factura",
            "id_pago",
            "id_tarifa",
            "id_confirmacion",
            "sub_total",
            "total_pagado",
        ]
        read_only_fields = ["numero_factura"]


class ArqueoRequestSerializer(serializers.Serializer):
    id_turno = serializers.IntegerField()
    recaudo_fisico = serializers.DecimalField(max_digits=12, decimal_places=2)
    observaciones = serializers.CharField(
        required=False, allow_blank=True, allow_null=True
    )


class ArqueoResponseSerializer(serializers.Serializer):
    total_sistema = serializers.DecimalField(max_digits=12, decimal_places=2)
    recaudo_fisico = serializers.DecimalField(max_digits=12, decimal_places=2)
    diferencia = serializers.DecimalField(max_digits=12, decimal_places=2)
    estado = serializers.CharField(max_length=30)
