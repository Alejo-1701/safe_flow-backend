"""Reglas de nomenclatura de torres y apartamentos.

Funciones puras (sin base de datos) para poder probarlas de forma aislada.

- Torres: por número ("1", "2", ...) o por letra ("A", "B", ...).
- Apartamentos:
  - PISO_UNIDAD: piso seguido de la unidad con `digitos` cifras.
    Con 2 dígitos: piso 1, unidad 1 -> "101"; piso 12, unidad 3 -> "1203".
  - CONSECUTIVO: numeración corrida de la torre con `digitos` cifras.
    Con 2 dígitos: "01", "02", ... (piso 2, unidad 1 con 4 por piso -> "05").
"""
import re

NUMERO = "NUMERO"
LETRA = "LETRA"
PISO_UNIDAD = "PISO_UNIDAD"
CONSECUTIVO = "CONSECUTIVO"

MAX_TORRES_LETRA = 26   # A-Z
MAX_TORRES_NUMERO = 99


def max_torres(nomenclatura: str) -> int:
    return MAX_TORRES_LETRA if nomenclatura == LETRA else MAX_TORRES_NUMERO


def nombre_torre(indice: int, nomenclatura: str) -> str:
    """Nombre de la torre número `indice` (desde 1): 1 -> "A" o "1"."""
    if not 1 <= indice <= max_torres(nomenclatura):
        raise ValueError(f"Índice de torre fuera de rango: {indice}.")
    if nomenclatura == LETRA:
        return chr(ord("A") + indice - 1)
    return str(indice)


def nombre_torre_valido(nombre: str, nomenclatura: str) -> bool:
    if nomenclatura == LETRA:
        return re.fullmatch(r"[A-Z]", nombre or "") is not None
    return re.fullmatch(r"[1-9]\d?", nombre or "") is not None


def error_capacidad(formato: str, digitos: int, num_pisos: int, aptos_por_piso: int) -> str | None:
    """Mensaje de error si la torre no cabe en el formato, o None si cabe."""
    limite = 10 ** digitos - 1
    if formato == PISO_UNIDAD and aptos_por_piso > limite:
        return (
            f"Con {digitos} dígito(s) por unidad caben máximo {limite} apartamentos por piso "
            f"(la torre tiene {aptos_por_piso})."
        )
    if formato == CONSECUTIVO and num_pisos * aptos_por_piso > limite:
        return (
            f"Con {digitos} dígito(s) caben máximo {limite} apartamentos por torre "
            f"(la torre tiene {num_pisos * aptos_por_piso})."
        )
    return None


def formatear_apto(piso: int, unidad: int, *, formato: str, digitos: int, aptos_por_piso: int) -> str:
    """Número de apartamento para un piso y una unidad (ambos desde 1)."""
    if piso < 1 or not 1 <= unidad <= aptos_por_piso:
        raise ValueError(f"Piso {piso} o unidad {unidad} fuera de rango.")
    if formato == PISO_UNIDAD:
        if unidad >= 10 ** digitos:
            raise ValueError(f"La unidad {unidad} no cabe en {digitos} dígito(s).")
        return f"{piso}{unidad:0{digitos}d}"
    consecutivo = (piso - 1) * aptos_por_piso + unidad
    if consecutivo >= 10 ** digitos:
        raise ValueError(f"El apartamento {consecutivo} no cabe en {digitos} dígito(s).")
    return f"{consecutivo:0{digitos}d}"


def ubicar_apto(numero: str, *, formato: str, digitos: int, num_pisos: int, aptos_por_piso: int):
    """Devuelve (piso, unidad) si `numero` es válido para la torre; si no, None."""
    numero = (numero or "").strip()
    if formato == PISO_UNIDAD:
        coincidencia = re.fullmatch(rf"([1-9]\d*)(\d{{{digitos}}})", numero)
        if not coincidencia:
            return None
        piso, unidad = int(coincidencia.group(1)), int(coincidencia.group(2))
    else:
        if not re.fullmatch(rf"\d{{{digitos}}}", numero):
            return None
        consecutivo = int(numero)
        if consecutivo < 1:
            return None
        piso = (consecutivo - 1) // aptos_por_piso + 1
        unidad = (consecutivo - 1) % aptos_por_piso + 1
    if not (1 <= piso <= num_pisos and 1 <= unidad <= aptos_por_piso):
        return None
    return piso, unidad


def ejemplo_apto(formato: str, digitos: int, aptos_por_piso: int = 4) -> str:
    """Ejemplo legible del formato, para mensajes de error."""
    return formatear_apto(1, 1, formato=formato, digitos=digitos, aptos_por_piso=aptos_por_piso)
