from django.db import models

from config.fields import FixedCharField, IntegerForeignKey


class PersonaReferencia(models.Model):
    """
    Modelo de referencia de solo lectura hacia la tabla 'personas' en Neon.
    Evita modificar la carpeta 'personas/' de otros integrantes del equipo.
    """
    num_documento = models.CharField(primary_key=True, max_length=10)
    tipo_documento = FixedCharField(max_length=2)
    primer_nombre = models.CharField(max_length=50)
    segundo_nombre = models.CharField(max_length=50, blank=True, null=True)
    primer_apellido = models.CharField(max_length=50)
    segundo_apellido = models.CharField(max_length=50)

    class Meta:
        managed = False
        db_table = 'personas'

    def __str__(self):
        return f"{self.num_documento} - {self.primer_nombre} {self.primer_apellido}"


class Apartamento(models.Model):
    id_apartamento = models.SmallAutoField(primary_key=True)
    torre = models.CharField(max_length=10)
    numero_apto = models.CharField(max_length=10)
    doc_propietario = models.ForeignKey(
        PersonaReferencia,
        on_delete=models.DO_NOTHING,
        db_column='doc_propietario',
        related_name='apartamentos'
    )

    class Meta:
        managed = False
        db_table = 'apartamento'

    def __str__(self):
        return f"Torre {self.torre} - Apto {self.numero_apto}"


class Parqueadero(models.Model):
    id_parqueadero = models.CharField(primary_key=True, max_length=20)
    tipo_celda = models.CharField(max_length=20)
    estado = models.CharField(max_length=20)
    id_apto_asignado = IntegerForeignKey(
        Apartamento,
        on_delete=models.DO_NOTHING,
        db_column='id_apto_asignado',
        related_name='parqueaderos',
        blank=True,
        null=True
    )

    class Meta:
        managed = False
        db_table = 'parqueadero'

    def __str__(self):
        return f"Celda {self.id_parqueadero} ({self.estado})"


class AsambleaCopropietarios(models.Model):
    id_asamblea = models.SmallAutoField(primary_key=True, db_column="id_asamblea")
    numero_acta = models.CharField(max_length=20)
    fecha_reunion = models.DateField()
    art_referencia = models.CharField(max_length=30)
    des_acuerdo = models.TextField()

    class Meta:
        managed = False
        db_table = "asamblea_copropietarios"

class ConfiguracionConjunto(models.Model):
    """Fila única con las reglas del conjunto: nomenclatura y cupos de parqueo."""

    NUMERO = "NUMERO"
    LETRA = "LETRA"
    NOMENCLATURAS_TORRE = ((NUMERO, "Número (Torre 1)"), (LETRA, "Letra (Torre A)"))

    PISO_UNIDAD = "PISO_UNIDAD"
    CONSECUTIVO = "CONSECUTIVO"
    FORMATOS_APTO = ((PISO_UNIDAD, "Piso + unidad (101)"), (CONSECUTIVO, "Consecutivo (01)"))

    id_config = models.SmallIntegerField(primary_key=True, default=1)
    nombre_conjunto = models.CharField(max_length=100)
    nomenclatura_torre = models.CharField(max_length=10, choices=NOMENCLATURAS_TORRE)
    formato_apto = models.CharField(max_length=15, choices=FORMATOS_APTO)
    digitos_unidad = models.SmallIntegerField(default=2)
    cupos_carro = models.SmallIntegerField(default=0)
    cupos_moto = models.SmallIntegerField(default=0)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = "configuracion_conjunto"

    @classmethod
    def actual(cls):
        return cls.objects.filter(pk=1).first()


class Torre(models.Model):
    id_torre = models.SmallAutoField(primary_key=True)
    # Coincide con apartamento.torre (no hay FK en la base: se valida en la API)
    nombre = models.CharField(max_length=10, unique=True)
    num_pisos = models.SmallIntegerField()
    aptos_por_piso = models.SmallIntegerField()

    class Meta:
        managed = False
        db_table = "torre"
        ordering = ["id_torre"]

    def __str__(self):
        return f"Torre {self.nombre}"
