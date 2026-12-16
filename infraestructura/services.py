"""Servicios de infraestructura con efectos en la base de datos."""
import re

from django.db.models import Count, Q

from .models import Parqueadero

# tipo_celda en la base -> prefijo del id de las celdas que crea el sistema
TIPOS_CUPO = {"Carro": "C", "Moto": "M"}
ESTADO_INICIAL = "Disponible"
MAX_CUPOS = 999  # el id usa 3 cifras: C-001 ... C-999


def _siguientes_ids(prefijo: str, cantidad: int) -> list[str]:
    patron = re.compile(rf"{prefijo}-(\d+)")
    usados = {
        int(m.group(1))
        for id_ in Parqueadero.objects.filter(id_parqueadero__startswith=f"{prefijo}-")
        .values_list("id_parqueadero", flat=True)
        if (m := patron.fullmatch(id_))
    }
    ids, numero = [], 1
    while len(ids) < cantidad:
        if numero not in usados:
            ids.append(f"{prefijo}-{numero:03d}")
        numero += 1
    return ids


def sincronizar_cupos(config) -> dict:
    """Crea las celdas que faltan hasta llegar a los cupos configurados.

    Nunca borra celdas: si hay más que el cupo, solo informa cuántas sobran,
    porque pueden estar ocupadas o asignadas a un apartamento.
    Debe llamarse dentro de una transacción.
    """
    resumen = {}
    for tipo, prefijo in TIPOS_CUPO.items():
        cupo = config.cupos_carro if tipo == "Carro" else config.cupos_moto
        existentes = Parqueadero.objects.filter(tipo_celda__iexact=tipo).count()
        faltan = max(cupo - existentes, 0)
        if faltan:
            Parqueadero.objects.bulk_create(
                Parqueadero(id_parqueadero=id_, tipo_celda=tipo, estado=ESTADO_INICIAL)
                for id_ in _siguientes_ids(prefijo, faltan)
            )
        resumen[tipo.lower()] = {
            "cupo": cupo,
            "existentes": existentes,
            "creadas": faltan,
            "sobrantes": max(existentes - cupo, 0),
        }
    return resumen


def conteo_celdas() -> dict:
    """Celdas por tipo en una sola consulta."""
    return Parqueadero.objects.aggregate(**{
        tipo.lower(): Count("pk", filter=Q(tipo_celda__iexact=tipo)) for tipo in TIPOS_CUPO
    })
