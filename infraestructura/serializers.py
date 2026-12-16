from rest_framework import serializers

from . import nomenclatura as nom
from .models import Apartamento, AsambleaCopropietarios, ConfiguracionConjunto, Parqueadero, Torre
from .services import MAX_CUPOS


def aptos_fuera_de_formato(nombre_torre, num_pisos, aptos_por_piso, config):
    """Apartamentos ya registrados en la torre que no cabrían con esta configuración."""
    return [
        numero
        for numero in Apartamento.objects.filter(torre__iexact=nombre_torre)
        .order_by("numero_apto")
        .values_list("numero_apto", flat=True)
        if nom.ubicar_apto(
            numero,
            formato=config.formato_apto,
            digitos=config.digitos_unidad,
            num_pisos=num_pisos,
            aptos_por_piso=aptos_por_piso,
        ) is None
    ]


def validar_ubicacion(torre, numero, config=None):
    """Normaliza y valida torre y número de apartamento contra la configuración.

    Sin configuración del conjunto solo recorta espacios (comportamiento previo).
    Devuelve (torre, numero) o lanza ValidationError con el campo afectado.
    """
    torre = (torre or '').strip()
    numero = (numero or '').strip()
    config = config or ConfiguracionConjunto.actual()
    if config is None:
        return torre, numero

    torre = torre.upper()
    registrada = Torre.objects.filter(nombre=torre).first()
    if not registrada:
        raise serializers.ValidationError({'torre': f'La torre «{torre}» no está registrada en el conjunto.'})
    if nom.ubicar_apto(
        numero,
        formato=config.formato_apto,
        digitos=config.digitos_unidad,
        num_pisos=registrada.num_pisos,
        aptos_por_piso=registrada.aptos_por_piso,
    ) is None:
        ejemplo = nom.ejemplo_apto(config.formato_apto, config.digitos_unidad, registrada.aptos_por_piso)
        raise serializers.ValidationError({
            'numero_apto': (
                f'«{numero}» no es válido en la Torre {torre}: use el formato {ejemplo} '
                f'({registrada.num_pisos} pisos, {registrada.aptos_por_piso} apartamentos por piso).'
            )
        })
    return torre, numero


def _lista_corta(valores, maximo=5):
    texto = ", ".join(valores[:maximo])
    return texto + ("…" if len(valores) > maximo else "")


class ResidenteResumenSerializer(serializers.Serializer):
    num_documento = serializers.CharField()
    nombre_completo = serializers.CharField()
    id_apartamento = serializers.IntegerField()


class ApartamentoSerializer(serializers.ModelSerializer):
    propietario_nombre = serializers.SerializerMethodField(read_only=True)
    residentes = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Apartamento
        fields = [
            'id_apartamento',
            'torre',
            'numero_apto',
            'doc_propietario',
            'propietario_nombre',
            'residentes',
        ]
        read_only_fields = ['id_apartamento']

    def validate(self, attrs):
        if 'torre' not in attrs and 'numero_apto' not in attrs:
            return attrs
        torre, numero = validar_ubicacion(
            attrs.get('torre', getattr(self.instance, 'torre', '')),
            attrs.get('numero_apto', getattr(self.instance, 'numero_apto', '')),
        )
        duplicado = Apartamento.objects.filter(torre__iexact=torre, numero_apto=numero)
        if self.instance is not None:
            duplicado = duplicado.exclude(pk=self.instance.pk)
        if duplicado.exists():
            raise serializers.ValidationError(
                {'numero_apto': f'El apartamento {numero} de la Torre {torre} ya existe.'}
            )
        attrs['torre'], attrs['numero_apto'] = torre, numero
        return attrs

    def get_propietario_nombre(self, obj) -> str | None:
        if obj.doc_propietario:
            return f"{obj.doc_propietario.primer_nombre} {obj.doc_propietario.primer_apellido}".strip()
        return None

    def get_residentes(self, obj):
        out = []
        for r in obj.residentes.all():
            p = getattr(r, 'numero_documento', None)
            if not p:
                continue
            nombre = " ".join(
                [x for x in [p.primer_nombre, p.segundo_nombre, p.primer_apellido, p.segundo_apellido] if x]
            ).strip()
            out.append({
                'num_documento': p.num_documento,
                'nombre_completo': nombre,
                'id_apartamento': r.id_apartamento_id,
            })
        return out


class ParqueaderoSerializer(serializers.ModelSerializer):
    apartamento_detalle = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Parqueadero
        fields = [
            'id_parqueadero',
            'tipo_celda',
            'estado',
            'id_apto_asignado',
            'apartamento_detalle',
        ]

    def get_apartamento_detalle(self, obj) -> str:
        if obj.id_apto_asignado:
            return f"Torre {obj.id_apto_asignado.torre} - Apto {obj.id_apto_asignado.numero_apto}"
        return "Sin asignar / Visitantes"

    def validate_id_parqueadero(self, value):
        return value.strip().upper()


class AsambleaCopropietariosSerializer(serializers.ModelSerializer):
    class Meta:
        model = AsambleaCopropietarios
        fields = ["id_asamblea", "numero_acta", "fecha_reunion", "art_referencia", "des_acuerdo"]
        read_only_fields = ["id_asamblea"]


class ConfiguracionConjuntoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConfiguracionConjunto
        fields = [
            'nombre_conjunto',
            'nomenclatura_torre',
            'formato_apto',
            'digitos_unidad',
            'cupos_carro',
            'cupos_moto',
            'actualizado_en',
        ]
        read_only_fields = ['actualizado_en']
        extra_kwargs = {
            'digitos_unidad': {'min_value': 1, 'max_value': 3},
            'cupos_carro': {'min_value': 0, 'max_value': MAX_CUPOS},
            'cupos_moto': {'min_value': 0, 'max_value': MAX_CUPOS},
        }

    def validate_nombre_conjunto(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Escriba el nombre del conjunto.')
        return value

    def validate(self, attrs):
        """No permite una configuración que deje torres o apartamentos existentes fuera de formato."""
        nueva = ConfiguracionConjunto(**{**self._actuales(), **attrs})
        errores = []
        for torre in Torre.objects.all():
            if not nom.nombre_torre_valido(torre.nombre, nueva.nomenclatura_torre):
                errores.append(f'La Torre {torre.nombre} no usa la nomenclatura elegida.')
                continue
            capacidad = nom.error_capacidad(
                nueva.formato_apto, nueva.digitos_unidad, torre.num_pisos, torre.aptos_por_piso
            )
            if capacidad:
                errores.append(f'Torre {torre.nombre}: {capacidad}')
                continue
            malos = aptos_fuera_de_formato(torre.nombre, torre.num_pisos, torre.aptos_por_piso, nueva)
            if malos:
                errores.append(
                    f'Torre {torre.nombre}: {len(malos)} apartamento(s) no cumplen el formato ({_lista_corta(malos)}).'
                )
        errores.extend(self._errores_torres_sin_registrar(nueva))
        if errores:
            raise serializers.ValidationError({'non_field_errors': errores})
        return attrs

    @staticmethod
    def _errores_torres_sin_registrar(nueva):
        """Apartamentos cuya torre aún no está en la tabla `torre`.

        Sin pisos ni apartamentos por piso no se puede revisar el rango, pero sí
        que el nombre de la torre y el número usen la nomenclatura elegida. Sin
        esta revisión, con la tabla `torre` vacía se aceptaba cualquier
        nomenclatura aunque los apartamentos existentes no la cumplieran.
        """
        registradas = {nombre.upper() for nombre in Torre.objects.values_list('nombre', flat=True)}
        por_torre = {}
        for torre, numero in Apartamento.objects.order_by('torre', 'numero_apto').values_list('torre', 'numero_apto'):
            nombre = (torre or '').strip().upper()
            if nombre not in registradas:
                por_torre.setdefault(nombre, []).append(numero)

        # Límites máximos: solo se descarta lo que ningún tamaño de torre admitiría.
        if nueva.formato_apto == nom.PISO_UNIDAD:
            pisos, aptos_por_piso = 10 ** 3, 10 ** nueva.digitos_unidad - 1
        else:
            pisos, aptos_por_piso = 10 ** nueva.digitos_unidad, 1

        errores = []
        for nombre, numeros in por_torre.items():
            if not nom.nombre_torre_valido(nombre, nueva.nomenclatura_torre):
                errores.append(f'Hay apartamentos en la Torre {nombre}, que no usa la nomenclatura elegida.')
                continue
            malos = [
                numero for numero in numeros
                if nom.ubicar_apto(
                    numero,
                    formato=nueva.formato_apto,
                    digitos=nueva.digitos_unidad,
                    num_pisos=pisos,
                    aptos_por_piso=aptos_por_piso,
                ) is None
            ]
            if malos:
                errores.append(
                    f'Torre {nombre}: {len(malos)} apartamento(s) no cumplen el formato ({_lista_corta(malos)}).'
                )
        return errores

    def _actuales(self):
        if self.instance is None:
            return {}
        return {campo: getattr(self.instance, campo) for campo in self.Meta.fields if campo != 'actualizado_en'}


class TorreSerializer(serializers.ModelSerializer):
    capacidad = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Torre
        fields = ['id_torre', 'nombre', 'num_pisos', 'aptos_por_piso', 'capacidad']
        read_only_fields = ['id_torre']
        extra_kwargs = {
            # La unicidad se valida en validate() sin distinguir mayúsculas
            'nombre': {'validators': []},
            'num_pisos': {'min_value': 1, 'max_value': 99},
            'aptos_por_piso': {'min_value': 1, 'max_value': 99},
        }

    def get_capacidad(self, obj) -> int:
        return obj.num_pisos * obj.aptos_por_piso

    def validate(self, attrs):
        config = ConfiguracionConjunto.actual()
        if config is None:
            raise serializers.ValidationError(
                {'non_field_errors': ['Configure primero el conjunto (nomenclatura y formato).']}
            )
        actual = self.instance
        nombre = (attrs.get('nombre', getattr(actual, 'nombre', '')) or '').strip().upper()
        num_pisos = attrs.get('num_pisos', getattr(actual, 'num_pisos', None))
        aptos_por_piso = attrs.get('aptos_por_piso', getattr(actual, 'aptos_por_piso', None))

        if not nom.nombre_torre_valido(nombre, config.nomenclatura_torre):
            ejemplo = 'una letra de la A a la Z' if config.nomenclatura_torre == nom.LETRA else 'un número del 1 al 99'
            raise serializers.ValidationError({'nombre': f'El nombre de la torre debe ser {ejemplo}.'})

        repetida = Torre.objects.filter(nombre=nombre)
        if actual is not None:
            repetida = repetida.exclude(pk=actual.pk)
        if repetida.exists():
            raise serializers.ValidationError({'nombre': f'La Torre {nombre} ya existe.'})

        if actual is not None and nombre != actual.nombre and Apartamento.objects.filter(
            torre__iexact=actual.nombre
        ).exists():
            raise serializers.ValidationError(
                {'nombre': 'No se puede renombrar: la torre ya tiene apartamentos registrados.'}
            )

        capacidad = nom.error_capacidad(config.formato_apto, config.digitos_unidad, num_pisos, aptos_por_piso)
        if capacidad:
            raise serializers.ValidationError({'aptos_por_piso': capacidad})

        malos = aptos_fuera_de_formato(nombre, num_pisos, aptos_por_piso, config)
        if malos:
            raise serializers.ValidationError({
                'num_pisos': f'Hay apartamentos registrados que quedarían por fuera: {_lista_corta(malos)}.'
            })

        attrs['nombre'] = nombre
        return attrs


class GenerarTorresSerializer(serializers.Serializer):
    cantidad = serializers.IntegerField(min_value=1, max_value=nom.MAX_TORRES_NUMERO)
    num_pisos = serializers.IntegerField(min_value=1, max_value=99)
    aptos_por_piso = serializers.IntegerField(min_value=1, max_value=99)
