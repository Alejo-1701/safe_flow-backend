"""Registro de usuarios en una sola operación atómica.

Crea persona, perfil de acceso, contacto y el registro propio del rol.
Si cualquier paso falla, no queda nada a medias (transaction.atomic).
"""
from datetime import date

from django.contrib.auth.hashers import make_password
from django.db import transaction

from infraestructura.models import Apartamento
from personas.models import (
    Administrador,
    GuardiaSeguridad,
    Persona,
    PersonaCorreo,
    PersonaTelefono,
    Residente,
    Rol,
)

from .models import Perfil

GUARDA = "GUARDA"
PROPIETARIO = "PROPIETARIO"
RESIDENTE = "RESIDENTE"
ADMINISTRADOR = "ADMINISTRADOR"

# Nombres aceptados en la tabla roles (la base de Neon usa "Guarda").
NOMBRES_ROL = {
    GUARDA: ("Guarda", "Guardia"),
    PROPIETARIO: ("Propietario",),
    RESIDENTE: ("Residente",),
    ADMINISTRADOR: ("Administrador",),
}


def buscar_rol(rol: str):
    return Rol.objects.filter(nombre_rol__in=NOMBRES_ROL[rol]).first()


def nombre_completo(persona) -> str:
    partes = [persona.primer_nombre, persona.segundo_nombre, persona.primer_apellido, persona.segundo_apellido]
    return " ".join(p for p in partes if p)


@transaction.atomic
def registrar_usuario(datos: dict) -> dict:
    """`datos` ya validado por RegistroUsuarioSerializer."""
    rol = datos["rol"]
    empresa = datos.get("empresa")  # EmpresaVigilancia, solo guardas

    persona = Persona.objects.create(
        num_documento=datos["num_documento"],
        tipo_documento=datos["tipo_documento"],
        primer_nombre=datos["primer_nombre"],
        segundo_nombre=datos.get("segundo_nombre") or None,
        primer_apellido=datos["primer_apellido"],
        segundo_apellido=datos["segundo_apellido"],
        id_rol=datos["rol_db"],
        nit_empresa=empresa,
    )
    Perfil.objects.create(
        doc_persona=persona,
        contrasenia=make_password(datos["contrasenia"]),
        estado_perfil=True,
    )
    if datos.get("telefono"):
        PersonaTelefono.objects.create(doc_persona=persona, telefono=datos["telefono"])
    if datos.get("email"):
        PersonaCorreo.objects.create(doc_persona=persona, email=datos["email"])

    apartamentos = []
    reside_en = None

    if rol == GUARDA:
        GuardiaSeguridad.objects.create(numero_documento=persona, empresa=empresa.nombre_empresa)
    elif rol == ADMINISTRADOR:
        Administrador.objects.create(
            numero_documento=persona, rol="Administrador", inicio_gestion=date.today()
        )
    elif rol == RESIDENTE:
        reside_en = datos["apartamento"]
    elif rol == PROPIETARIO:
        for item in datos.get("apartamentos", []):
            existente = item.get("existente")
            if existente is not None:
                anterior = existente.doc_propietario_id
                existente.doc_propietario_id = persona.num_documento
                existente.save(update_fields=["doc_propietario"])
                apto, accion = existente, "transferido"
            else:
                apto = Apartamento.objects.create(
                    torre=item["torre"], numero_apto=item["numero_apto"], doc_propietario_id=persona.num_documento
                )
                anterior, accion = None, "creado"
            apartamentos.append({
                "id_apartamento": apto.id_apartamento,
                "torre": apto.torre,
                "numero_apto": apto.numero_apto,
                "accion": accion,
                "propietario_anterior": anterior,
            })
            if item.get("reside"):
                reside_en = apto

    if reside_en is not None:
        Residente.objects.create(numero_documento=persona, id_apartamento=reside_en)

    return {
        "num_documento": persona.num_documento,
        "nombre_completo": nombre_completo(persona),
        "rol": datos["rol_db"].nombre_rol,
        "apartamentos": apartamentos,
        "reside_en": (
            {"id_apartamento": reside_en.id_apartamento, "torre": reside_en.torre, "numero_apto": reside_en.numero_apto}
            if reside_en is not None
            else None
        ),
    }
